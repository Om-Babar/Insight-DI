"""Walk-forward stacking. Fit the weights before opening the Phase 2 test file."""
import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy import sparse
from ensemble_folds import OUT
from business_forecast import RESULT, HORIZONS


def wide(frame):
    return frame.pivot(index=['fold','origin','date','actual'],columns='model',
                       values='prediction').reset_index()


def wape(y,p):
    return 100*np.abs(y-p).sum()/y.sum()


def weights(train,names):
    x = train[names].to_numpy()/1e6
    y = train.actual.to_numpy()/1e6
    n,k = x.shape
    adaptive = np.array([s.startswith('Adaptive') for s in names],float)
    adaptive /= adaptive.sum()
    error = np.abs(x-y[:,None]).mean(axis=0)
    inverse = error**-2
    # Minimize absolute error, with long/high-revenue folds weighted equally to others.
    mass = 1/train.groupby('fold').actual.transform('sum').to_numpy()*1e6
    slack = -sparse.eye(n)
    constraints = sparse.bmat([[sparse.csr_matrix(x),slack],[sparse.csr_matrix(-x),slack]])
    fit = linprog(np.r_[np.zeros(k),mass],A_ub=constraints,b_ub=np.r_[y,-y],
                  A_eq=np.r_[np.ones(k),np.zeros(n)][None,:],b_eq=[1],
                  bounds=[(0,.8)]*k+[(0,None)]*n,method='highs')
    if not fit.success:
        raise RuntimeError(fit.message)
    stack = fit.x[:k]
    return {'Adaptive mean':adaptive,'Inverse error':inverse/inverse.sum(),
            'Absolute error stack':stack,'Regularized stack':.5*(adaptive+stack)}


def train():
    df = pd.read_csv(OUT/'validation_predictions.csv')
    assert df.date.max() < '2023-07-01'
    names = sorted(df.model.unique())
    rows, params = [], []
    for h in HORIZONS:
        table = wide(df[df.days==h])
        folds = sorted(table.fold.unique())
        assert len(folds)==6 and table.notna().all().all()
        for f in folds[2:]:
            past = table[table.fold<f]
            val = table[table.fold==f]
            assert past.date.max() < val.date.min()
            for method,w in weights(past,names).items():
                rows.append([h,f,method,wape(val.actual,val[names]@w)])
        for method,w in weights(table,names).items():
            params.extend([h,method,m,v] for m,v in zip(names,w))
    cv = pd.DataFrame(rows,columns=['days','fold','method','wape'])
    cv.to_csv(OUT/'rolling_validation.csv',index=False)
    best = cv.groupby(['days','method']).wape.mean().reset_index().sort_values('wape').drop_duplicates('days')
    best.to_csv(OUT/'selection.csv',index=False)
    pd.DataFrame(params,columns=['days','method','model','weight']).to_csv(OUT/'weights.csv',index=False)
    print(best)


def test():
    selection = pd.read_csv(OUT/'selection.csv').set_index('days')
    params = pd.read_csv(OUT/'weights.csv')
    prior = pd.read_csv(RESULT/'selection.csv').set_index('days')
    df = pd.read_csv(RESULT/'predictions.csv')
    rows,outputs = [],[]
    for h in HORIZONS:
        t = wide(df[df.days==h])
        assert t.date.min()=='2023-07-01' and t.notna().all().all()
        base = t[prior.at[h,'model']]
        for method,group in params[params.days==h].groupby('method'):
            w = group.set_index('model').weight
            assert np.isclose(w.sum(),1) and w.min()>=0
            p = t[w.index]@w
            selected = method==selection.at[h,'method']
            rows.append([h,method,selected,wape(t.actual,base),wape(t.actual,p)])
            if selected:
                outputs.append(t[['date','origin','actual']].assign(days=h,baseline=base,ensemble=p))
    scores = pd.DataFrame(rows,columns=['days','method','selected','baseline','ensemble'])
    scores.to_csv(OUT/'scores.csv',index=False)
    pd.concat(outputs).to_csv(OUT/'predictions.csv',index=False)
    print(scores.to_string(index=False))
    print(scores[scores.selected][['baseline','ensemble']].mean())


if __name__=='__main__':
    train()
    test()
