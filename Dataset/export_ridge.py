"""Export portable trained coefficients, historical evaluation and log-error radii."""
import json
import joblib
import numpy as np
import pandas as pd
from forecast_intervals import ROOT, forecasts, totals, interval

old,test = forecasts()
bundle = {}
for h in (7,30,90):
    models = joblib.load(ROOT/'phase2'/f'models_{h}.joblib')
    pipe = models['Adaptive Ridge 35'][0]
    scaler,reg = pipe.steps[0][1],pipe.steps[1][1]
    for w in (14,35,56):
        np.testing.assert_allclose(models[f'Adaptive Ridge {w}'][0][-1].coef_,reg.coef_)
    t = test[test.days==h]
    err = t.forecast-t.actual
    name = 'Adaptive Ridge 35' if h==7 else 'Adaptive Ridge Ensemble'
    metrics = dict(model_name=name,test_days=len(t),mae=err.abs().mean(),
        rmse=np.sqrt((err**2).mean()),mape=(err.abs()/t.actual).mean()*100,
        relative_error_pct=100*err.abs().sum()/t.actual.sum(),
        r2_score=1-(err**2).sum()/((t.actual-t.actual.mean())**2).sum())
    history = pd.concat([old[old.days==h],t])
    bundle[h] = dict(windows=[35] if h==7 else [14,35,56],
        intercept=reg.intercept_-reg.coef_@(scaler.mean_/scaler.scale_),
        weights=dict(zip(scaler.feature_names_in_,reg.coef_/scaler.scale_)),
        daily=interval(history.tail(180),1)[1],total=interval(totals(history),1)[1],metrics=metrics)
(ROOT.parents[1]/'backend/app/services/ridge.json').write_text(json.dumps(bundle,indent=2))
# Publish only aggregate synthetic history, never individual customer records.
source = ROOT.parent/'output/final'
orders = pd.read_csv(source/'orders.csv')
daily = orders.groupby('order_date').total_amount.sum().round(2)
promos = pd.read_csv(source/'promotions.csv')[['start_date','end_date','discount_pct','festival']]
(ROOT.parents[1]/'backend/app/services/simulation.json').write_text(json.dumps(
    dict(history=daily.to_dict(),promos=promos.to_dict('records')),indent=2))
