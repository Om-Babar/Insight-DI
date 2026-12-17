"""Select settings by expanding-window WAPE, then replay two synthetic histories."""
import json
from itertools import product
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import TransformedTargetRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from train_forecast import load, features, candidates, HORIZONS, ROOT, OUT

DEST = ROOT / 'optimized'
CUT = 911
FOLDS = list(range(CUT-540, CUT, 90))


def settings():
    for alpha, view, log in product([.1, 2, 20, 100], ['full','calendar','events'], [False, True]):
        yield 'Ridge', dict(alpha=alpha, view=view, log=log)
    for alpha, annual in product([.1, 1, 10], [0, 2, 4]):
        yield 'Harmonic', dict(alpha=alpha, annual=annual)
    for depth, rate, count in product([2,3,5], [.045,.1], [80,160]):
        yield 'XGBoost', dict(max_depth=depth, learning_rate=rate, n_estimators=count)
    for leaves, minimum, rate in product([5,9,15], [3,5], [.04,.08]):
        yield 'LightGBM', dict(num_leaves=leaves, min_child_samples=minimum, learning_rate=rate)
    for leaf, depth in product([1,3,6], [6,None]):
        yield 'Random Forest', dict(min_samples_leaf=leaf, max_depth=depth, n_estimators=100, n_jobs=1)


def design(cal, hist, h):
    events = cal[['is_weekend','midweek','q4','early_year','planned_discount_pct','sale']
                 + list(cal.filter(regex='^event_'))]
    views = {'full':features(cal,hist,h), 'calendar':cal, 'events':events}
    frame = events.drop(columns=['is_weekend','midweek','sale']).copy()
    day = (cal.index - pd.Timestamp('2021-01-01')).days.to_numpy()
    for period, count in [(7,3),(365.25,4)]:
        for k in range(1,count+1):
            angle = 2*np.pi*k*day/period
            frame[f'sin_{period}_{k}'] = np.sin(angle)
            frame[f'cos_{period}_{k}'] = np.cos(angle)
            if period>7 and k in (2,4):
                views[k] = frame.copy()
        if period==7:
            views[0] = frame.copy()
    return views


def fit_predict(name, params, views, y, start, stop):
    x = views[params.get('view',params.get('annual','full'))]
    if name in ('Ridge','Harmonic'):
        model = Ridge(alpha=params['alpha'])
        if name=='Ridge':
            model = make_pipeline(StandardScaler(),model)
        if params.get('log', True):
            model = TransformedTargetRegressor(regressor=model,func=np.log,inverse_func=np.exp)
    else:
        model = candidates()[name].set_params(**params)
    train = x.iloc[:start].dropna()
    model.fit(train, y.loc[train.index])
    pred = np.maximum(0,model.predict(x.iloc[start:stop]))
    assert np.isfinite(pred).all()
    return model, pred


def score(y,p):
    return 100*np.abs(np.asarray(y)-p).sum()/np.sum(y)


def tune(inputs):
    y,cal,hist = (v.iloc[:CUT] for v in inputs)
    trials = []
    for h in HORIZONS:
        views = design(cal,hist,h)
        for name,params in settings():
            row = dict(days=h,model=name,params=json.dumps(params))
            for i in FOLDS:
                end = i+90//h*h
                _,pred = fit_predict(name,params,views,y,i,end)
                row[str(y.index[i].date())] = score(y.iloc[i:end],pred)
            trials.append(row)
        print('Tuned',h,flush=True)
    trials = pd.DataFrame(trials)
    folds = list(trials.columns[3:])
    trials['cv_wape'] = trials[folds].mean(axis=1)
    trials.to_csv(DEST/'trials.csv',index=False)
    best = trials.sort_values('cv_wape').drop_duplicates(['days','model']).copy()
    best['selected'] = ~best.days.duplicated()
    best.to_csv(DEST/'selection.csv',index=False)
    # Nested evaluation selects using only earlier folds at each outer cutoff.
    nested = []
    for h, group in trials.groupby('days'):
        for j in range(3,len(folds)):
            pick = group.loc[group[folds[:j]].mean(axis=1).idxmin()]
            baseline = group[(group.model=='Ridge') & (group.params==json.dumps(dict(alpha=20,view='full',log=False)))].iloc[0]
            nested.append([h,folds[j],pick.model,pick.params,pick[folds[j]],baseline[folds[j]]])
    pd.DataFrame(nested,columns=['days','start','model','params','wape','original']).to_csv(DEST/'nested.csv',index=False)
    return best


def replay(inputs, best, label):
    y,cal,hist = inputs
    results, predictions = [], []
    for h in HORIZONS:
        views = design(cal,hist,h)
        stop = CUT+(len(y)-CUT)//h*h
        actual = y.iloc[CUT:stop]
        models = {}
        def record(name,pred,selected):
            results.append([h,name,selected,score(actual,pred),np.mean(abs(actual-pred))])
            for j,(date,value) in enumerate(actual.items()):
                predictions.append([h,name,y.index[CUT+j//h*h-1],date,value,pred[j]])
        _,base = fit_predict('Ridge',dict(alpha=20,log=False),views,y,CUT,stop)
        record('Original Ridge',base,False)
        if label=='test':
            old = pd.read_csv(OUT/'test_predictions.csv',parse_dates=['date'])
            old = old[(old.days==h)&(old.model=='Ridge')]
            assert old.date.tolist()==list(actual.index)
            np.testing.assert_allclose(base,old.prediction)
        for r in best[best.days==h].itertuples():
            model,pred = fit_predict(r.model,json.loads(r.params),views,y,CUT,stop)
            record(r.model,pred,r.selected)
            models[r.model]=(r.params,model)
        if label=='test':
            joblib.dump(models,DEST/f'models_{h}.joblib',compress=3)
    scores = pd.DataFrame(results,columns=['days','model','selected','wape','mae'])
    scores.to_csv(DEST/f'{label}_scores.csv',index=False)
    pd.DataFrame(predictions,columns=['days','model','origin','date','actual','prediction']).to_csv(
        DEST/f'{label}_predictions.csv',index=False)
    print(label,scores.groupby('model').wape.mean().sort_values(),flush=True)


if __name__=='__main__':
    DEST.mkdir(exist_ok=True)
    inputs = load()
    best = tune(inputs)
    replay(inputs,best,'test')
    replay(load(ROOT.parent/'.replication_821'),best,'replication')
