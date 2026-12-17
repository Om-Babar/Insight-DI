from datetime import date, timedelta

import pandas as pd
import pytest

from app.services.rca_discovery import attribute, contributions
from app.services.rca_metrics import DIMS

DAY = date(2024, 10, 3)


@pytest.mark.parametrize("metric,total", [
    ("revenue", 80), ("gross_revenue", 120), ("gross_profit", 50),
    ("aov", 40), ("order_count", 3), ("return_rate", 50),
    ("cancellation_rate", 100/3),
])
def test_split_baskets(metric, total):
    frame = pd.DataFrame(dict(order_id=[1,1,2,3], paid=[5000,3000,2000,0],
        refund=[0,0,2000,0], cost=[2000,1000,0,0], gross=[6000,4000,2000,0],
        fulfilled=[True,True,True,False], returned=[False,False,True,False],
        cancelled=[False,False,False,True]))
    assert contributions(frame, metric).sum() == pytest.approx(total)


def test_discovery_reconciles_and_preserves_drill():
    frame = pd.DataFrame(dict(day=[DAY-timedelta(days=i) for i in (14,7,0,0,1,7*-1)],
        value=[80,100,30,20,999,999], product_id=list("ababab"), product_name=list("ABABAB"),
        channel=["web","shop","web","shop","web","shop"], category=list("xxyxyy"),
        customer_segment=[None,"old","new","new","new","new"]))
    point = dict(expected=100, deviation_abs=-50)
    report = attribute(frame,list(DIMS),DAY,point)
    assert report["days"] == 2
    for rows in report["groups"].values():
        assert sum(r["delta"] for r in rows)+report["adjustment"] == pytest.approx(-50)
    assert report["groups"]["category"][0]["effect"] == "Driver"
    assert report["groups"]["category"][1]["effect"] == "Offset"
    nested = attribute(frame,list(DIMS),DAY,point,"category","x")
    assert nested["change"] == report["groups"]["category"][0]["delta"]
    assert sum(r["delta"] for r in nested["groups"]["product_id"]) == -70
