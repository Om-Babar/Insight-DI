"""Reconcile bounds with booked revenue and test future-outcome isolation."""
from forecast_intervals import OUT,ROOT,HORIZONS,forecasts,backtest
import numpy as np
import pandas as pd

old,test=forecasts()
r=pd.read_csv(OUT/'ranges.csv',parse_dates=['origin','date','latest_history'])
truth=pd.read_csv(ROOT/'test.csv',parse_dates=['date']).set_index('date').daily_revenue
assert (r.latest_history<=r.origin).all()
assert ((0<r.lower)&(r.lower<=r.forecast)&(r.forecast<=r.upper)).all()
assert r.covered.eq((r.actual>=r.lower)&(r.actual<=r.upper)).all()
for h in HORIZONS:
    daily=r[(r.days==h)&(r.level=='daily')]
    total=r[(r.days==h)&(r.level=='total')]
    assert len(total)==len(truth)//h and len(daily)==h*len(total)
    np.testing.assert_allclose(daily.actual,truth.iloc[:len(daily)])
    np.testing.assert_allclose(total.actual,truth.iloc[:len(daily)].to_numpy().reshape(-1,h).sum(axis=1))
    np.testing.assert_allclose(total.forecast,daily.groupby('origin').forecast.sum())
    for origin in total.origin:
        before=old[old.days==h]
        changed=test[test.days==h].copy()
        changed.loc[changed.date>origin,'actual']*=5
        # Recalculate this horizon with all unknown outcomes corrupted.
        replay=backtest(before,changed)
        cols=['lower','upper']
        np.testing.assert_allclose(replay.loc[replay.origin==origin,cols],r.loc[(r.days==h)&(r.origin==origin),cols])
    print(h,'passed; median daily interval width as % of forecast',
          round(((daily.upper-daily.lower)/daily.forecast).median()*100,1))
