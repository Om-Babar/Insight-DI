"""Offline scenario variant. No database connection or platform output paths."""
from dataclasses import asdict
from pathlib import Path
import json
import numpy as np
import pandas as pd
from dataset_generator.config.parameters import DatasetConfig
from dataset_generator.config.festivals import VERIFIED_FESTIVAL_CALENDAR_2024
from dataset_generator.generators import (generate_customers, generate_products, generate_promotions,
    generate_competitors, generate_marketing, generate_orders_and_items)
from dataset_generator.generators.demand_engine import DemandEngine
from dataset_generator.generators.inventory import ReturnLedger

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'forecast_scenarios'
CACHE = ROOT / '.scenario_cache'
CFG = DatasetConfig(random_seed=247, generator_version='forecast-scenarios-2',
                    num_customers=5000, num_products=500, num_orders=300000,
                    start_date='2021-01-01', end_date='2023-12-31')
DATES = pd.date_range(CFG.start_date,CFG.end_date)
# Scenario shifts, not claims about historical holidays.
SHIFTS = {'holi':(4,-7,-17), 'raksha_bandhan':(3,-8,11),
          'navratri_dussehra':(3,-7,12), 'diwali':(3,-8,11),
          'summer_sale':(-5,4,0), 'monsoon_sale':(6,-4,9)}


def drivers():
    rng = np.random.default_rng(248)
    d = pd.DataFrame(index=DATES)
    d['pay_window'] = (DATES.day<=5)|(DATES.day>=28)
    d['price_war'] = (DATES>='2022-04-01')&(DATES<='2022-08-31')
    d['supplier_delay'] = ((DATES>='2022-10-08')&(DATES<='2022-11-03')) | (
        (DATES>='2023-06-04')&(DATES<='2023-06-28'))
    d['expansion'] = np.clip((DATES-pd.Timestamp('2023-01-01')).days/180,0,1)
    d['temperature_c'] = (25+9*np.sin((DATES.dayofyear-70)*2*np.pi/365)
                          +rng.normal(0,2,len(d))).round(1)
    d['campaign_efficiency'] = np.repeat(rng.uniform(.76,1.24,37),30)[:len(d)]
    d.index = DATES.strftime('%Y-%m-%d')
    return d


class ScenarioDemand(DemandEngine):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.conditions = drivers().to_dict('index')
        # Replace the template dates throughout demand generation.
        self.festival_by_date.clear()
        events = {v['festival_key']:v for v in VERIFIED_FESTIVAL_CALENDAR_2024}
        for p in self.promotions_df.itertuples():
            if p.festival in events:
                for day in pd.date_range(p.start_date,p.end_date):
                    self.festival_by_date[day.date().isoformat()] = events[p.festival]
        # Carry the latest in-stock quote forward, never a future average.
        self.product_base_comp_price = dict(zip(self.products_df.product_id,self.products_df.selling_price))
        self.beauty = self.products_df.category.eq('Beauty & Personal Care').to_numpy()
        self.electronics = self.products_df.category.eq('Electronics').to_numpy()

    def get_date_seasonality_factor(self,cur_date):
        d = self.conditions[cur_date.isoformat()]
        return (super().get_date_seasonality_factor(cur_date)
                * (1.14 if d['pay_window'] else 1)
                * (.83 if d['price_war'] else 1)
                * (1+.23*d['expansion']))

    def get_marketing_lift(self,date_str):
        return 1+(super().get_marketing_lift(date_str)-1)*self.conditions[date_str]['campaign_efficiency']

    def compute_daily_product_demand_weights(self,cur_date,promo_discount_pct):
        day = cur_date.isoformat()
        for pid in self.product_base_comp_price:
            quote = self.competitor_price_lookup.get((pid,day))
            if quote is not None:
                self.product_base_comp_price[pid] = quote
        w = super().compute_daily_product_demand_weights(cur_date,promo_discount_pct)
        d = self.conditions[day]
        w[self.beauty] *= 1+.05*max(d['temperature_c']-28,0)
        w[self.electronics] *= 1+.32*d['expansion']
        return w/w.sum()


def simulate():
    rng = np.random.default_rng(CFG.random_seed)
    d = drivers()
    customers = generate_customers(CFG,rng)
    # Allow later cohorts to enter throughout the simulation.
    customers.loc[3000:,'registration_date'] = rng.choice(d.index,2000)
    products = generate_products(CFG,rng)
    promotions = generate_promotions(CFG,rng)
    for p in promotions.itertuples():
        shift = SHIFTS.get(p.festival,(0,0,0))[int(p.start_date[:4])-2021]
        for col in ['start_date','end_date']:
            date = pd.Timestamp(getattr(p,col))+pd.Timedelta(days=shift)
            promotions.at[p.Index,col] = date.date().isoformat()
    competitors = generate_competitors(CFG,products,promotions,rng)
    war = competitors.date.map(d.price_war)
    competitors.loc[war,'competitor_price'] = (competitors.loc[war,'competitor_price']*.86).round(2)
    marketing = generate_marketing(CFG,promotions,rng)
    scale = 1+.4*marketing.date.map(d.expansion)
    marketing['spend'] = (marketing.spend*scale).round(2)
    for col in ['impressions','clicks','conversions']:
        factor = scale if col!='conversions' else scale*marketing.date.map(d.campaign_efficiency)
        marketing[col] = (marketing[col]*factor).round().astype(int)
    print('Generating candidate baskets',flush=True)
    orders,items = generate_orders_and_items(CFG,customers,products,promotions,competitors,
                                             marketing,rng,engine_cls=ScenarioDemand)
    return dict(customers=customers,products=products,promotions=promotions,
                competitors=competitors,marketing=marketing,orders=orders,order_items=items)


def fulfill(tables):
    """Reserve each basket atomically. Cancelled baskets never consume stock."""
    rng = np.random.default_rng(249)
    products, orders, items = (tables[k] for k in ('products','orders','order_items'))
    pids = products.product_id.to_numpy()
    indices = dict(zip(pids,range(len(pids))))
    levels = products.reorder_level.to_numpy()
    stock = products.current_stock.to_numpy(copy=True)
    delayed = products.category.isin(['Electronics','Fashion','Beauty & Personal Care']).to_numpy()
    baskets = {}
    for oid,pid,q in items[['order_id','product_id','quantity']].itertuples(index=False,name=None):
        baskets.setdefault(oid,[]).append((indices[pid],q))
    rejected = set()
    inventory = []
    audit = drivers()
    counts = []
    returns = ReturnLedger()
    by_day = dict(list(orders.groupby('order_date')))
    empty = orders.iloc[:0]
    for date in audit.index:
        group = by_day.get(date, empty)
        opening = stock.copy()
        lost = 0
        for oid,status,due in group[['order_id','order_status','return_date']].itertuples(index=False,name=None):
            basket = baskets.pop(oid)
            if status == "Cancelled":
                continue
            if any(stock[i]<q for i,q in basket):
                rejected.add(oid)
                lost += 1
            else:
                for i,q in basket:
                    stock[i] -= q
                    returns.schedule(date,i,q,status,due)
        counts.append((date,len(group),lost))
        sold = opening-stock
        returned = np.zeros_like(stock)
        for i,q in returns.receive(date).items():
            returned[i] = q
        stock += returned
        eligible = (stock<=levels)&(rng.random(len(stock))<.85)
        if audit.at[date,'supplier_delay']:
            eligible[delayed] = False
        arrivals = (eligible*levels*rng.uniform(2.5,4.5,len(stock))).astype(int)
        stock += arrivals
        inventory.append(pd.DataFrame(dict(product_id=pids,date=date,opening_stock=opening,
            units_sold=sold,restocked_units=arrivals+returned,closing_stock=stock.copy(),
            stockout_flag=(stock==0).astype(int))))
    inv = pd.concat(inventory,ignore_index=True)
    inv.insert(0,'inventory_id',[f'INV{i:08d}' for i in range(1,len(inv)+1)])
    tables['inventory'] = inv
    products['current_stock'] = stock
    tables['orders'] = orders[~orders.order_id.isin(rejected)].copy()
    tables['order_items'] = items[~items.order_id.isin(rejected)].copy()
    summary = pd.DataFrame(counts,columns=['date','attempts','rejected']).set_index('date')
    return audit.join(summary)


def publish(tables):
    from dataset_generator.validation.validator_runner import run_full_validation
    from prepare_forecast import build_splits
    audit = fulfill(tables)
    OUT.mkdir(exist_ok=True)
    passed,report,_ = run_full_validation(tables,CFG,output_dir=OUT)
    if not passed:
        raise ValueError(report['all_hard_gate_failures'])
    raw = OUT/'raw'
    raw.mkdir(exist_ok=True)
    for name,frame in tables.items():
        frame.to_csv(raw/f'{name}.csv',index=False)
    audit.to_csv(OUT/'simulation_audit.csv',index_label='date')
    (OUT/'config.json').write_text(json.dumps(dict(generator=asdict(CFG),
        campaign_shifts_days=SHIFTS,rows={k:len(v) for k,v in tables.items()}),indent=2))
    build_splits(OUT,expected_orders=int(audit.attempts.sum()-audit.rejected.sum()))


if __name__=='__main__':
    publish(simulate())
