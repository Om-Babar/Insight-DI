import csv,sys,math
from datetime import date
from types import SimpleNamespace
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'backend/app/services'))
from adaptive import predict
def rows(name):
    with (root/'forecast_scenarios'/name).open() as f:
        return list(csv.DictReader(f))
history={date.fromisoformat(r['date']):float(r['daily_revenue']) for part in ['train','validation','test'] for r in rows(part+'.csv')}
promos=[SimpleNamespace(start_date=date.fromisoformat(p['start_date']),end_date=date.fromisoformat(p['end_date']),festival=p['festival'],discount_pct=float(p['discount_pct'])) for p in rows('raw/promotions.csv')]
saved=rows('explanations/daily.csv')
for r in rows('explanations/total.csv'):
    origin=date.fromisoformat(r['origin'])
    result=predict({d:v for d,v in history.items() if d<=origin},promos,int(r['days']))
    assert abs(result['total_projected_revenue']-float(r['forecast']))<.005
    subset=[p for p in saved if p['origin']==r['origin'] and p['days']==r['days']]
    for p,expected in zip(result['forecast'],subset,strict=True):
        assert abs(p['predicted_value']-float(expected['forecast']))<.005
        for k,v in zip(['baseline','weekday','quarter','promotion','pay_window','annual_cycle','recent_sales'],p['contributions'].values(),strict=True):
            assert abs(v-float(expected[k]))<.005
print('Matched',len(saved),'daily forecasts and explanations')
