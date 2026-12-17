from datetime import datetime, timezone, timedelta
from app.pricing import recommend

NOW = datetime.now(timezone.utc)


def offer(amount, status="In Stock", age=1, match="Similar"):
    return dict(price=amount, stock_status=status, match=match, price_band="Within range",
                scraped_at=(NOW-timedelta(hours=age)).isoformat())


def run(cost=60, prices=(90, 90), **kwargs):
    return recommend(100,cost,12,[offer(i) for i in prices],"similar",now=NOW,**kwargs)


def test_floor_rounds_up():
    assert run(80.01)["floor"] == 100.02
    assert run(80.01)["action"] == "Protect margin"


def test_clamp():
    assert run(79)["suggested"] == 98.75
    assert run(80)["suggested"] == 100
    assert run(70,minimum=35)["action"] == "Protect margin"


def test_actions():
    assert run()["suggested"] == 95
    assert run(prices=(110,120))["suggested"] == 105
    assert run(prices=(100,100))["action"] == "Hold"


def test_missing():
    assert run(None)["suggested"] is None
    assert run(prices=(80,))["suggested"] is None


def test_stock():
    result=recommend(100,60,10,[offer(90,"Out of Stock"),offer(70,age=49)],"similar")
    assert result["opportunity"] and result["count"]==0
    assert recommend(100,60,0,[],"exact")["action"]=="Restock"


def test_exact():
    r=recommend(100,60,5,[offer(80),dict(offer(120,match="Exact match"),change_pct=-10)],"exact")
    assert r["suggested"]==105 and r["opportunity"]
