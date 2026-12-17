from train_long_range import *

models=json.loads((OUT/'models.json').read_text())
df=pd.read_csv(OUT/'backtest.csv')
history,promos=read(ROOT/'forecast_scenarios/raw')
platform,events=read(ROOT/'output/final')
for y,year in [(history,2023),(platform,2024)]:
    print(year,'sales',sum(v for d,v in y.items() if d.year==year))
for h in [6,12]:
    m=models[str(h)]
    assert m['cutoff']=='2023-12-31' and m['months']==h
    rows=df[(df.year==2024)&(df.horizon==h)]
    assert rows.month.nunique()==len(rows)==12
    for iso,g in rows.groupby('origin'):
        origin=date.fromisoformat(iso)
        known={d:v for d,v in {**history,**platform}.items() if d<=origin}
        base=level(known,[p for p in promos+events if p.end_date<=origin],origin)
        for lead,row in enumerate(g.itertuples(),1):
            day=date.fromisoformat(row.month)
            assert day==first(origin,lead)
            assert abs(row.actual-truth(platform,day))<.01
            assert abs(row.forecast-estimate(m,day,lead,[],base))<.01
        print(h,iso,g.forecast.sum(),g.actual.sum(),100*(g.forecast.sum()/g.actual.sum()-1))
    metrics=pd.read_csv(OUT/'scores.csv')
    for key in ['forecast','scenario']:
        v=metrics[(metrics.year==2024)&(metrics.months==h)&(metrics['mode']==key)].iloc[0]
        assert np.isclose(100*sum(abs(getattr(r,key)-r.actual) for r in rows.itertuples())/rows.actual.sum(),v.monthly_wape)
        assert np.isclose(100*sum(abs(g[key].sum()-g.actual.sum()) for _,g in rows.groupby('origin'))/rows.actual.sum(),v.period_wape)
print('Replay checks passed')
