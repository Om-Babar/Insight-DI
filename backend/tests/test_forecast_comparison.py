from datetime import date, timedelta
from types import SimpleNamespace
from app.services.adaptive import contextual


def test_calendar():
    history = {date(2024,12,31)-timedelta(days=i):800000 for i in range(366)}
    template = SimpleNamespace(start_date=date(2024,1,20),end_date=date(2024,1,26),
                               discount_pct=18.4,festival='republic_day')
    confirmed = SimpleNamespace(start_date=date(2025,1,21),end_date=date(2025,1,26),
                                discount_pct=20,festival='republic_day')
    for h in (7,30,90):
        result = contextual(history,[template],h,True)
        c = result['comparison']
        assert c['year_total']==h*800000
        assert abs(sum(c['changes'].values())-result['expected_change_abs'])<.01
        assert (c['scenario_delta']>0)==(h>7)
    assert contextual(history,[template,confirmed],30,True)['comparison']['scenario_delta']==0
    del history[date(2024,1,1)]
    assert contextual(history,[],30)['comparison']['year_pct'] is None
    leap = {date(2024,2,27)-timedelta(days=i):800000 for i in range(366)}
    assert contextual(leap,[],7)['comparison']['matched_days']==6
