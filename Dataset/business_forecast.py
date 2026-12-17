"""Offline Phase 2. Run with the forecasting environment from Dataset."""
import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from train_forecast import load, candidates, HORIZONS, ROOT

DATA = ROOT.parent / 'forecast_scenarios'
RESULT = DATA / 'phase2'
CUT = 911
FOLDS = range(CUT-540,CUT,90)


def observations(history):
    def read(name):
        return pd.read_csv(DATA/'raw'/f'{name}.csv')
    daily = history.copy()
    def grouped(df):
        return df.groupby(pd.to_datetime(df.date))
    products = read('products').set_index('product_id')
    quotes = read('competitors')
    quotes = quotes[quotes.availability=='In Stock'].copy()
    quotes['relative_price'] = (quotes.competitor_price*(1-quotes.competitor_discount/100)
                                /quotes.product_id.map(products.selling_price))
    daily['competitor_ratio'] = grouped(quotes).relative_price.median().reindex(daily.index).ffill()
    inv = read('inventory')
    inv['low'] = inv.closing_stock <= inv.product_id.map(products.reorder_level)
    daily['low_stock'] = grouped(inv).low.mean()
    daily['stockout'] = grouped(inv).stockout_flag.mean()
    ads = grouped(read('marketing'))[['clicks','conversions']].sum()
    daily['conversion'] = ads.conversions/ads.clicks.clip(lower=1)
    orders = read('orders').rename(columns={'order_date':'date'})
    orders['repeat'] = orders.customer_id.duplicated()
    daily['repeat_share'] = grouped(orders).repeat.mean()
    daily['basket_value'] = daily.revenue/daily.orders
    items = read('order_items')
    items['date'] = items.order_id.map(orders.set_index('order_id').date)
    items['electronics'] = items.product_id.map(products.category).eq('Electronics')
    daily['electronics_share'] = grouped(items).electronics.mean()
    assert daily.notna().all().all()
    return daily


def design(cal,daily,h):
    base = cal[['is_weekend','midweek','q4','early_year','planned_discount_pct','sale']
               +list(cal.filter(regex='^event_'))].copy()
    plan = base.copy()
    plan['payday'] = ((plan.index.day<=5)|(plan.index.day>=28)).astype(int)
    plan['overlap'] = (cal.filter(regex='^event_').sum(axis=1)>1).astype(int)
    plan['summer'] = np.sin(2*np.pi*(plan.index.day_of_year-70)/365.25)
    # All realized observations are at least h days old, including on day h.
    lag = daily.shift(h)
    market = plan.copy()
    market['relative_price'] = lag.competitor_ratio
    market['stockout_7'] = lag.stockout.rolling(7).mean()
    market['conversion_28'] = lag.conversion.rolling(28).mean()
    full = market.copy()
    for col in ['low_stock','basket_value','repeat_share','electronics_share','revenue','orders','spend']:
        full[col+'_28'] = lag[col].rolling(28).mean()
    return {'base':base,'plan':plan,'market':market,'full':full}


def configs(h):
    yield 'Previous Ridge','base',h==7,0
    for view in ['plan','market','full']:
        yield 'Ridge '+view,view,True,0
    for days in (14,35,56):
        yield f'Adaptive Ridge {days}','plan',True,days
    for name in ['XGBoost','LightGBM','Random Forest']:
        yield name,'full',False,0


def run(y,views,h,start,end,save=False):
    stop = start+(end-start)//h*h
    rows,artifacts = [],{}
    for name,view,log,window in configs(h):
        x = views[view]
        train = x.iloc[:start].dropna()
        model = (make_pipeline(StandardScaler(),Ridge(alpha=20)) if 'Ridge' in name
                 else candidates()[name])
        target = y.loc[train.index]
        model.fit(train,np.log(target) if log else target)
        artifacts[name] = (model,view,log,window)
        for i in range(start,stop,h):
            test = x.iloc[i:i+h]
            pred = model.predict(test)
            if window:
                # Estimate recent demand shift from completed days only.
                residual = np.log(y.iloc[i-window:i].values)-model.predict(x.iloc[i-window:i])
                pred += np.median(residual)
            forecast = np.maximum(0,np.exp(pred) if log else pred)
            rows.extend((h,name,y.index[start],y.index[i-1],d,y.at[d],p)
                        for d,p in zip(test.index,forecast,strict=True))
    if save:
        joblib.dump(artifacts,RESULT/f'models_{h}.joblib',compress=3)
    df = pd.DataFrame(rows,columns=['days','model','fold','origin','date','actual','prediction'])
    assert np.isfinite(df.prediction).all()
    return df


def score(df):
    return 100*(df.prediction-df.actual).abs().sum()/df.actual.sum()


def main():
    RESULT.mkdir(exist_ok=True)
    y,cal,history = load(DATA)
    daily = observations(history)
    designs = {h:design(cal,daily,h) for h in HORIZONS}
    folds = []
    for h in HORIZONS:
        for start in FOLDS:
            df = run(y,designs[h],h,start,start+90)
            for name,g in df.groupby('model'):
                folds.append([h,name,y.index[start],score(g)])
        print('Validated',h,flush=True)
    cv = pd.DataFrame(folds,columns=['days','model','fold','wape'])
    cv.to_csv(RESULT/'validation.csv',index=False)
    ranking = cv.groupby(['days','model']).wape.mean().reset_index().sort_values('wape')
    winners = ranking.drop_duplicates('days').set_index('days')
    winners.to_csv(RESULT/'selection.csv')
    print(winners,flush=True)
    predictions = pd.concat([run(y,designs[h],h,CUT,len(y),True) for h in HORIZONS])
    predictions.to_csv(RESULT/'predictions.csv',index=False)
    scores = pd.DataFrame([[h,name,score(g),winners.at[h,'model']==name]
                          for (h,name),g in predictions.groupby(['days','model'])],
                          columns=['days','model','wape','selected'])
    scores.to_csv(RESULT/'scores.csv',index=False)
    print(scores.pivot(index='model',columns='days',values='wape').round(3))
    print('Selected mean',scores[scores.selected].wape.mean())


if __name__=='__main__':
    main()

