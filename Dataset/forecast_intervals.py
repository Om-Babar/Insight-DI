"""Offline 90% empirical prediction intervals, with past-only rolling calibration."""
from pathlib import Path
from math import ceil
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent/'forecast_scenarios'
SOURCE = ROOT/'ensemble'
OUT = ROOT/'intervals'
TARGET = .90
HORIZONS = (7,30,90)


def forecasts():
    old = pd.read_csv(SOURCE/'validation_predictions.csv',parse_dates=['origin','date'])
    models = ['Adaptive Ridge 14','Adaptive Ridge 35','Adaptive Ridge 56']
    old = old[old.model.isin(models)].pivot(index=['days','origin','date','actual'],
                                           columns='model',values='prediction')
    assert old[models].notna().all().all()
    old['forecast'] = old[models].mean(axis=1)
    old.loc[7,'forecast'] = old.loc[7,'Adaptive Ridge 35'].to_numpy()
    old = old[['forecast']].reset_index()
    test = pd.read_csv(SOURCE/'predictions.csv',parse_dates=['origin','date'])
    test['forecast'] = np.where(test.days==7,test.baseline,test.ensemble)
    assert old.date.max()<test.date.min()
    return old,test[old.columns]


def interval(history, predicted, target=TARGET):
    # Multiplicative errors scale with seasonal peaks. Use an observed order
    # statistic, reporting when there are too few examples for the target rank.
    errors = np.abs(np.log(history.actual/history.forecast)).to_numpy()
    n = len(errors)
    if not n or not np.isfinite(errors).all() or np.any(predicted<=0):
        raise ValueError('Expected positive forecasts and valid calibration history')
    rank = ceil((n+1)*target)
    radius = np.sort(errors)[min(n,rank)-1]
    return predicted*np.exp(-radius), predicted*np.exp(radius), n, rank>n


def totals(df):
    return df.groupby(['days','origin'],as_index=False).agg(
        date=('date','max'),actual=('actual','sum'),forecast=('forecast','sum'))


def backtest(old,test):
    outputs=[]
    for h in HORIZONS:
        past = old[old.days==h].sort_values('date')
        future = test[test.days==h].sort_values('date')
        for group in (past,future):
            assert group.groupby('origin').size().eq(h).all()
            assert not group.date.duplicated().any()
            assert (group.date-group.origin).dt.days.between(1,h).all()
        for level,base,held in [('daily',past,future),('total',totals(past),totals(future))]:
            for origin,block in held.groupby('origin'):
                # Freeze the range for the entire block. Only completed blocks
                # can update subsequent forecasts.
                history = base[base.date<=origin].sort_values('date')
                if level=='daily':
                    history = history.tail(180)
                lo,hi,n,limited = interval(history,block.forecast)
                outputs.append(block.assign(level=level,lower=lo,upper=hi,
                    calibration_count=n,limited=limited,latest_history=history.date.max()))
                base = pd.concat([base,block],ignore_index=True)
    result = pd.concat(outputs,ignore_index=True)
    result['covered'] = result.actual.between(result.lower,result.upper)
    return result


if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    result = backtest(*forecasts())
    result.to_csv(OUT/'ranges.csv',index=False)
    summary = result.groupby(['level','days']).agg(inside=('covered','sum'),
        count=('covered','size'),coverage=('covered','mean'),limited=('limited','any'))
    summary['coverage'] *= 100
    summary.to_csv(OUT/'coverage.csv')
    print(summary)
    print(result[result.level=='total'].tail(2).to_string(index=False))
