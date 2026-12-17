"""Check the serialized data independently, including cross-table stock flows."""
from generate_scenarios import OUT, DATES, CFG
import json
import numpy as np
import pandas as pd


def verify():
    def read(name):
        return pd.read_csv(OUT/'raw'/f'{name}.csv')
    audit = pd.read_csv(OUT/'simulation_audit.csv',index_col='date')
    orders, items, inv = read('orders'), read('order_items'), read('inventory')
    products, promos = read('products'), read('promotions')
    assert json.loads((OUT/'validation_report.json').read_text())['hard_gates_passed']
    assert len(list((OUT/'raw').glob('*.csv')))==8
    assert audit.attempts.sum()==CFG.num_orders
    assert audit.rejected.sum()>0
    np.testing.assert_array_equal(orders.groupby('order_date').size(),audit.attempts-audit.rejected)
    assert len(inv)==len(products)*len(DATES)
    assert not inv.duplicated(['product_id','date']).any()
    previous = inv.groupby('product_id').closing_stock.shift()
    assert (inv.opening_stock==previous.fillna(inv.opening_stock)).all()
    assert (inv.units_sold<=inv.opening_stock).all()
    np.testing.assert_array_equal(products.current_stock,products.product_id.map(
        inv.groupby('product_id').closing_stock.last()))
    allocations = items.merge(orders[['order_id','order_date','order_status']],validate='many_to_one')
    sold = allocations[allocations.order_status!='Cancelled'].groupby(['order_date','product_id']).quantity.sum()
    actual = inv.set_index(['date','product_id']).units_sold
    assert sold.index.isin(actual.index).all()
    np.testing.assert_array_equal(sold.reindex(actual.index,fill_value=0),actual)
    parts = [pd.read_csv(OUT/f'{s}.csv',index_col='date') for s in ('train','validation','test')]
    assert list(map(len,parts))==[730,181,184]
    daily = pd.concat(parts)
    assert daily.index.tolist()==list(DATES.strftime('%Y-%m-%d'))
    assert daily.notna().all().all()
    np.testing.assert_allclose(daily.daily_revenue,orders.groupby('order_date').total_amount.sum())
    for key in ('holi','diwali','navratri_dussehra','raksha_bandhan'):
        assert promos.loc[promos.festival==key,'start_date'].str[5:].nunique()==3
    delayed = audit.groupby('supplier_delay')[['attempts','rejected']].sum()
    loss = 100*delayed.rejected/delayed.attempts
    assert loss[True]>loss[False]
    audit['orders'] = audit.attempts-audit.rejected
    audit['promo'] = daily.planned_discount_pct>0
    normal = audit[~audit.promo & ~audit.supplier_delay]
    paired = normal[normal.index.str[5:7].isin(['04','05','06','07','08'])]
    summary = dict(accepted=len(orders), rejected=int(audit.rejected.sum()),
        normal_loss_pct=float(loss[False]),delay_loss_pct=float(loss[True]),
        daily_orders_apr_aug=paired.groupby(paired.index.str[:4]).orders.mean().round(2).to_dict(),
        daily_orders_pay_window=normal.groupby('pay_window').orders.mean().round(2).to_dict(),
        daily_orders_sale=audit.groupby('promo').orders.mean().round(2).to_dict())
    print(json.dumps(summary,indent=2))
    (OUT/'checks.json').write_text(json.dumps(summary,indent=2))


if __name__=='__main__':
    verify()
