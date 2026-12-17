"""Reconstruct the selected ensemble and verify the Phase 2 comparison."""
import pandas as pd
import numpy as np
from ensemble_folds import OUT
from business_forecast import RESULT,HORIZONS

pred = pd.read_csv(OUT/'predictions.csv',parse_dates=['date','origin'])
base = pd.read_csv(RESULT/'predictions.csv',parse_dates=['date','origin'])
prior = pd.read_csv(RESULT/'scores.csv')
scores = pd.read_csv(OUT/'scores.csv')
validation = pd.read_csv(OUT/'rolling_validation.csv')
folds = pd.read_csv(OUT/'validation_predictions.csv')
assert folds.date.max()<'2023-07-01'
old = pd.read_csv(RESULT/'validation.csv').set_index(['days','fold','model'])
errors = folds.assign(err=(folds.prediction-folds.actual).abs()).groupby(['days','fold','model']).sum(numeric_only=True)
np.testing.assert_allclose(100*errors.err/errors.actual,old.loc[errors.index,'wape'])
for h in HORIZONS:
    g = pred[pred.days==h].set_index('date')
    assert g.index.equals(pd.date_range('2023-07-01',periods=184//h*h))
    assert (g.index-g.origin).dt.days.between(1,h).all()
    assert g.groupby('origin').size().eq(h).all()
    models = base[base.days==h].pivot(index='date',columns='model',values='prediction')
    chosen = scores[(scores.days==h)&scores.selected].iloc[0]
    assert chosen.method==validation[validation.days==h].groupby('method').wape.mean().idxmin()
    assert chosen.method=='Adaptive mean'
    np.testing.assert_allclose(g.ensemble,models.filter(regex='^Adaptive Ridge').mean(axis=1))
    assert np.isclose(chosen.baseline,prior[(prior.days==h)&prior.selected].wape.item())
    for col in ['baseline','ensemble']:
        assert np.isclose(100*(g.actual-g[col]).abs().mean()/g.actual.mean(),chosen[col])
    print(h,'days passed')
