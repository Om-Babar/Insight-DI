from datetime import date, timedelta
import pandas as pd
import pytest
from app.services.rca_reasons import explain_sales


@pytest.mark.parametrize("metric", ["gross_revenue", "revenue"])
@pytest.mark.parametrize("old,new", [(1,2),(2,1),(0,2),(1,0)])
def test_bridge(metric, old, new):
    day = date(2024,10,3)
    rows = []
    for offset,count in [(7,old),(0,new)]:
        for i in range(count+1):
            done = i < count
            rows.append(dict(day=day-timedelta(days=offset),order_id=i,fulfilled=done,
                cancelled=not done,returned=False,missing=False,cost=0,
                gross=10000*done,discount=(500 if offset else 1000)*done,
                paid=(9500 if offset else 9000)*done,refund=(0 if offset else 500)*done))
    report = explain_sales(pd.DataFrame(rows),day,metric,90)
    impacts = {r["name"]:r["impact"] for r in report["factors"]}
    assert sum(impacts.values()) == pytest.approx(new*(100 if metric=="gross_revenue" else 85)-90)
    if metric=="revenue":
        assert impacts["Total refunds"] == -5*new
        if old and new:
            assert impacts["Discount per basket"] == -5*new
