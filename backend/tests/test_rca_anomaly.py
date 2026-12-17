from datetime import date, timedelta
import numpy as np
import pytest
from app.services.rca_anomaly import detect

START = date(2024,1,1)


def series(noise=0):
    rng = np.random.default_rng(42)
    return {START+timedelta(days=i):1000+2*i+300*(i%7>=5)+rng.normal()*noise for i in range(180)}


def test_seasonal_cycle():
    rows=detect(series(),START+timedelta(days=150))
    assert len(rows)==30 and not any(r["is_anomaly"] for r in rows)
    assert all(abs(r["actual"]-r["expected"])<.01 for r in rows)


@pytest.mark.parametrize("delta",[800,-800])
def test_extreme(delta):
    data=series(10)
    target=max(data)
    data[target]+=delta
    row=detect(data,target)[0]
    assert row["robust_z"]*delta>0 and abs(row["robust_z"])>5
    assert row["isolation_score"]>0
    assert row["severity"]=="critical" and len(row["signals"])==2


def test_no_future_leakage_or_horizon_bias():
    data=series(15)
    target=max(data)-timedelta(days=4)
    first=detect(data,target-timedelta(days=10))[10]
    data[max(data)]+=100000
    assert first==detect(data,target)[0]


def test_short_history():
    assert detect(dict(list(series().items())[:20]),START)==[]


def test_flat():
    data=dict.fromkeys(series(),100.)
    data[max(data)]=0.
    rows=detect(data,max(data)-timedelta(days=1),rate=True)
    assert not rows[0]["is_anomaly"]
    assert rows[1]["is_anomaly"] and rows[1]["robust_z"] is None


def test_gaps_do_not_become_zero_sales():
    data=series(5)
    del data[max(data)-timedelta(days=1)]
    rows=detect(data,max(data)-timedelta(days=1))
    assert len(rows)==1 and rows[0]["method"]=="Weekday median"

