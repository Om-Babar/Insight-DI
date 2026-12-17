from explain_forecast import OUT,DATA,FACTORS,allocate
import pandas as pd
import numpy as np

ranges = pd.read_csv(DATA/'intervals/ranges.csv')
for level in ['daily','total']:
    df = pd.read_csv(OUT/f'{level}.csv')
    key = ['days','origin']+(['date'] if level=='daily' else [])
    expected = ranges[ranges.level==level].set_index(key).forecast.sort_index()
    actual = df.set_index(key).sort_index()
    assert actual.index.equals(expected.index)
    error = (actual.baseline+actual[FACTORS].sum(axis=1)-expected).abs()
    assert error.max()<.005 and error.notna().all()
    print(level,len(df),error.max())
    if level=='daily':
        assert df.loc[pd.to_datetime(df.date).dt.weekday==3,'weekday'].eq(0).all()
        assert df.loc[pd.to_datetime(df.date).dt.day.between(6,27),'pay_window'].eq(0).all()
# Analytic check: 100 baseline, factors x2 and x3. Split the 200 interaction equally.
effects = pd.DataFrame([np.log([2,3,1,1,1,1])],columns=FACTORS)
np.testing.assert_allclose(allocate(100,effects)[FACTORS],[[200,300,0,0,0,0]])
print('Interaction and inactive-factor checks passed')
