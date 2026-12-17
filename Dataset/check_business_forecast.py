"""Verify recorded scores, selection, model reload and forecast cutoffs."""
from business_forecast import DATA, RESULT, CUT, HORIZONS, load, observations, design
import pandas as pd
import numpy as np
import joblib

y,cal,history = load(DATA)
daily = observations(history)
cv = pd.read_csv(RESULT/'validation.csv')
scores = pd.read_csv(RESULT/'scores.csv')
data = pd.read_csv(RESULT/'predictions.csv',parse_dates=['date','origin'])
assert not data.duplicated(['days','model','date']).any()
assert cv.groupby(['days','model']).size().eq(6).all()
for h in HORIZONS:
    winner = cv[cv.days==h].groupby('model').wape.mean().idxmin()
    assert scores[(scores.days==h)&scores.selected].model.item()==winner
    artifacts = joblib.load(RESULT/f'models_{h}.joblib')
    views = design(cal,daily,h)
    stop = CUT+(len(y)-CUT)//h*h
    subset = data[data.days==h]
    assert subset.model.nunique()==10
    for name,g in subset.groupby('model'):
        assert g.date.tolist()==list(y.index[CUT:stop])
        assert (g.date-g.origin).dt.days.between(1,h).all()
        np.testing.assert_allclose(g.actual,y.iloc[CUT:stop])
        wape = 100*np.abs(g.actual-g.prediction).mean()/g.actual.mean()
        assert np.isclose(wape,scores[(scores.days==h)&(scores.model==name)].wape.item())
    model,key,log,window = artifacts[winner]
    for i in range(CUT,stop,h):
        hidden = daily.copy()
        hidden.iloc[i:] = np.nan
        masked = design(cal,hidden,h)
        for view,x in views.items():
            pd.testing.assert_frame_equal(x.iloc[i:i+h],masked[view].iloc[i:i+h])
        observed = y.iloc[:i].tail(window)
        adjustment = np.median(np.log(observed)-model.predict(masked[key].loc[observed.index]))
        expected = np.exp(model.predict(masked[key].iloc[i:i+h])+adjustment)
        recorded = subset[(subset.model==winner)&(subset.origin==y.index[i-1])]
        np.testing.assert_allclose(expected,recorded.prediction)
    print('Passed',h,winner)
print('Mean previous',scores[scores.model=='Previous Ridge'].wape.mean())
print('Validation mean',cv.groupby(['days','model']).wape.mean().groupby(level=0).min().mean())
