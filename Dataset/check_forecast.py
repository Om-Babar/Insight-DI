"""Run after train_forecast.py to verify time boundaries and saved models."""
import joblib
import pandas as pd
import numpy as np
from train_forecast import load, features, HORIZONS, OUT

y, calendar, history = load()
for h in HORIZONS:
    x = features(calendar, history, h)
    changed = history.copy()
    changed.iloc[911:] = -999
    pd.testing.assert_frame_equal(x.iloc[911:911+h], features(calendar, changed, h).iloc[911:911+h])
    for stage, start, end in [('validation',730,911),('test',911,1095)]:
        data = pd.read_csv(OUT / f'{stage}_predictions.csv', parse_dates=['date','origin'])
        data = data[data.days == h]
        assert data.model.nunique() == 7
        assert (data.date-data.origin).dt.days.between(1,h).all()
        assert data.date.between(y.index[start],y.index[end-1]).all()
        assert not data.duplicated(['model','date']).any()
        assert data.groupby('model').size().eq((end-start)//h*h).all()
        scores = pd.read_csv(OUT / f'{stage}_scores.csv')
        for name, frame in data.groupby('model'):
            np.testing.assert_allclose(frame.actual,y.loc[frame.date])
            wape = 100*(frame.actual-frame.prediction).abs().sum()/frame.actual.sum()
            assert np.isclose(wape,scores[(scores.days==h)&(scores.model==name)].wape_pct.item())
    for name, model in joblib.load(OUT / f'models_{h}.joblib').items():
        np.testing.assert_allclose(model.predict(x.iloc[911:911+h]),data[data.model==name].prediction.iloc[:h],rtol=1e-5)
    print(h, 'days passed')
