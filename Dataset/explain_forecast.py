"""Exact grouped Shapley allocation of saved log-Ridge forecasts in INR."""
from itertools import combinations
from math import comb
import joblib
import numpy as np
import pandas as pd
from business_forecast import DATA, RESULT, HORIZONS, load, design, observations

OUT = DATA/'explanations'
FACTORS = ['weekday','quarter','promotion','pay_window','annual_cycle','recent_sales']


def allocate(base, effects):
    # For a subset S, the counterfactual forecast is base * exp(sum(effects[S])).
    # Integrate marginal changes over all possible orders of adding the groups.
    n = len(FACTORS)
    out = pd.DataFrame(index=effects.index)
    for factor in FACTORS:
        others = [c for c in FACTORS if c!=factor]
        scale = np.zeros(len(effects))
        for k in range(n):
            for subset in combinations(others,k):
                scale += np.exp(effects[list(subset)].sum(axis=1).values)/(n*comb(n-1,k))
        out[factor] = base * scale * np.expm1(effects[factor])
    out['baseline'] = base
    out['forecast'] = base*np.exp(effects.sum(axis=1))
    return out


def explain(model,x,history,window):
    scaler,ridge = model.steps[0][1],model.steps[1][1]
    # Reference has all indicator flags off and the seasonal sine at zero.
    base = np.exp(model.predict(x.iloc[:1]*0)[0])
    changes = x.mul(ridge.coef_/scaler.scale_,axis=1)
    groups = dict(weekday=['is_weekend','midweek'],quarter=['q4','early_year'],
                  promotion=['planned_discount_pct','sale','overlap']+list(x.filter(regex='^event_')),
                  pay_window=['payday'],annual_cycle=['summer'])
    assert sorted(sum(groups.values(),[]))==sorted(x.columns)
    effects = pd.DataFrame({k:changes[cols].sum(axis=1) for k,cols in groups.items()})
    effects['recent_sales'] = [np.median(history.loc[:origin].tail(window)) for origin in x.index.get_level_values('origin')]
    return allocate(base,effects)


def generate():
    y,cal,history = load(DATA)
    history = observations(history)
    ranges = pd.read_csv(DATA/'intervals/ranges.csv',parse_dates=['date','origin'])
    results = []
    for h in HORIZONS:
        saved = joblib.load(RESULT/f'models_{h}.joblib')
        plan = design(cal,history,h)['plan']
        daily = ranges[(ranges.days==h)&(ranges.level=='daily')]
        x = plan.loc[daily.date].copy()
        x.index = pd.MultiIndex.from_frame(daily[['origin','date']])
        components = []
        for w in ([35] if h==7 else [14,35,56]):
            model,view,log,window = saved[f'Adaptive Ridge {w}']
            assert view=='plan' and log and w==window
            residuals = np.log(y)-model.predict(plan)
            components.append(explain(model,x,residuals,w))
        result = sum(components)/len(components)
        np.testing.assert_allclose(result.forecast,daily.forecast,rtol=0,atol=.005)
        results.append(result.reset_index().assign(days=h))
    daily = pd.concat(results,ignore_index=True)
    total = daily.groupby(['days','origin'],as_index=False)[['baseline',*FACTORS,'forecast']].sum()
    OUT.mkdir(exist_ok=True)
    for name,df in [('daily',daily),('total',total)]:
        df.to_csv(OUT/f'{name}.csv',index=False)
        print(name,len(df))
    print(daily[(daily.days==30)&(daily.date=='2023-11-12')].T)


if __name__=='__main__':
    generate()

