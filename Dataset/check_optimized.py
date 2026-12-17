"""Check saved forecasts, cutoff safety, and selected parameters."""
from optimize_forecast import DEST, CUT, ROOT, HORIZONS, design, load, score
import pandas as pd
import numpy as np
import json
import joblib

trials = pd.read_csv(DEST/'trials.csv')
best = pd.read_csv(DEST/'selection.csv')
assert trials.groupby('days').size().eq(63).all()
assert trials.iloc[:,3:].notna().all().all()
assert best.selected.sum()==3
for label,path in [('test',ROOT),('replication',ROOT.parent/'.replication_821')]:
    y,calendar,history = load(path)
    scores = pd.read_csv(DEST/f'{label}_scores.csv')
    data = pd.read_csv(DEST/f'{label}_predictions.csv',parse_dates=['origin','date'])
    assert not data.duplicated(['days','model','date']).any()
    for h in HORIZONS:
        stop = CUT+(len(y)-CUT)//h*h
        subset = data[data.days==h]
        assert subset.model.nunique()==6
        views = design(calendar,history,h)
        changed = history.copy()
        changed.iloc[CUT:] = -999
        hidden = design(calendar,changed,h)
        for k in views:
            pd.testing.assert_frame_equal(views[k].iloc[CUT:CUT+h],hidden[k].iloc[CUT:CUT+h])
        if label=='test':
            models = joblib.load(DEST/f'models_{h}.joblib')
        for name,group in subset.groupby('model'):
            assert group.date.tolist()==list(y.index[CUT:stop])
            assert (group.date-group.origin).dt.days.between(1,h).all()
            np.testing.assert_allclose(group.actual,y.iloc[CUT:stop])
            stored = scores[(scores.days==h)&(scores.model==name)].wape.item()
            assert np.isclose(stored,score(group.actual,group.prediction))
            if name=='Original Ridge':
                continue
            cv = best[(best.days==h)&(best.model==name)].iloc[0]
            assert np.isclose(cv.cv_wape,trials[(trials.days==h)&(trials.model==name)].cv_wape.min())
            if label=='test':
                params,model = models[name]
                assert params==cv.params
                spec = json.loads(params)
                x = views[spec.get('view',spec.get('annual','full'))]
                np.testing.assert_allclose(group.prediction,np.maximum(0,model.predict(x.iloc[CUT:stop])),rtol=1e-5)
        print(label,h,'passed')
    print(scores.pivot(index='model',columns='days',values='wape').round(4))
    print('selected average',scores[scores.selected].wape.mean())
