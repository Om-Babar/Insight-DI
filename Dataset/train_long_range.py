"""Fixed-origin monthly backtests. Never fit on platform sales."""
import sys,json
from pathlib import Path
from datetime import date,timedelta
from types import SimpleNamespace
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

ROOT=Path(__file__).resolve().parent
SERVICES=ROOT.parent/'backend/app/services'
sys.path.insert(0,str(SERVICES))
from long_range import first,level,features,estimate
from adaptive import campaign_windows
OUT=ROOT/'forecast_scenarios/long_range'
OUT.mkdir(exist_ok=True)


def read(folder):
    orders=pd.read_csv(folder/'orders.csv',usecols=['order_date','total_amount'])
    history={date.fromisoformat(d):v for d,v in orders.groupby('order_date').total_amount.sum().items()}
    promos=[SimpleNamespace(start_date=date.fromisoformat(p.start_date),end_date=date.fromisoformat(p.end_date),
             festival=p.festival,discount_pct=p.discount_pct) for p in pd.read_csv(folder/'promotions.csv').itertuples()]
    return history,promos


def truth(y,start):
    return sum(y[start+timedelta(days=i)] for i in range((first(start,1)-start).days))


def train(y,promos,h,cut):
    rows,targets=[],[]
    origin=date(2021,3,31)
    while first(origin,h+1)-timedelta(days=1)<=cut:
        base=level(y,promos,origin)
        for lead in range(1,h+1):
            start=first(origin,lead)
            rows.append(features(start,lead,promos))
            targets.append(np.log(truth(y,start)/((first(start,1)-start).days*base)))
        origin=first(origin,2)-timedelta(days=1)
    x=pd.DataFrame(rows)
    scaler=StandardScaler().fit(x)
    fit=Ridge(alpha=12).fit(scaler.transform(x),targets)
    weights=fit.coef_/scaler.scale_
    return dict(intercept=fit.intercept_-weights@scaler.mean_,weights=dict(zip(x.columns,weights)),
                cutoff=cut.isoformat(),months=h,training_pairs=len(rows))


def evaluate(y,promos,h,year,model):
    rows=[]
    for month in range(1,13,h):
        last=date(year,month,1)-timedelta(days=1)
        prior={d:v for d,v in y.items() if d<=last}
        known=[p for p in promos if p.end_date<=last]
        base=level(prior,known,last)
        plans,_=campaign_windows(known,last,first(last,1),first(last,h+1)-timedelta(days=1))
        for lead in range(1,h+1):
            start=first(last,lead)
            rows.append(dict(year=year,horizon=h,origin=last,month=start,actual=truth(y,start),
                        forecast=estimate(model,start,lead,[],base),
                        scenario=estimate(model,start,lead,plans,base)))
    return rows


if __name__=='__main__':
    history,promos=read(ROOT/'forecast_scenarios/raw')
    platform,events=read(ROOT/'output/final')
    models={}
    rows=[]
    for h in (6,12):
        for year in (2023,2024):
            cutoff=date(year-1,12,31)
            fit=train({d:v for d,v in history.items() if d<=cutoff},
                      [p for p in promos if p.end_date<=cutoff],h,cutoff)
            if year==2024:
                models[h]=fit
            rows+=evaluate({**history,**platform},promos+events,h,year,fit)
    (OUT/'models.json').write_text(json.dumps(models,indent=2))
    df=pd.DataFrame(rows)
    df.to_csv(OUT/'backtest.csv',index=False)
    metrics=[]
    for (year,h),g in df.groupby(['year','horizon']):
        for col in ('forecast','scenario'):
            error=g[col]-g.actual
            metrics.append([year,h,col,100*error.abs().sum()/g.actual.sum(),
                            100*error.groupby(g.origin).sum().abs().sum()/g.actual.sum()])
    scores=pd.DataFrame(metrics,columns=['year','months','mode','monthly_wape','period_wape'])
    scores.to_csv(OUT/'scores.csv',index=False)
    print(scores.round(3))
