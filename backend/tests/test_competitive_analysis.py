import pytest
from app.competitive_analysis import analyze, movement


def offer(price, match="Similar", band="Within range", stock="In Stock"):
    return dict(price=price, match=match, price_band=band, stock_status=stock)


def test_separate_benchmarks():
    result = analyze(100, [offer(200,"Exact match","Outside range"),offer(90),offer(120),
                           offer(30,band="Outside range"),offer(10,stock="Out of Stock")])
    assert result["exact"]["median"] == 200
    assert result["similar"]["median"] == 105
    assert result["similar"]["cheaper"] == 1


@pytest.mark.parametrize("price,expected", [(94,"Below"),(95,"Aligned"),(105,"Aligned"),(106,"Above")])
def test_boundary(price,expected):
    assert analyze(price,[offer(100)])["similar"]["position"] == expected


def test_no_reference():
    assert analyze(None,[offer(100)])["similar"] is None
    assert analyze(100,[])["exact"] is None


def test_changes():
    old = dict(price=100, original_price=125)
    new = dict(price=80, original_price=125)
    assert movement(new, old)["change_pct"] == -20
    assert movement(new, old)["discount_change"] == 16
    assert movement(old, new)["change_pct"] == 25
    assert movement(new, new)["discount_change"] == 0


def test_missing_values():
    assert movement(dict(price=80),None)["change"] is None
    assert movement(dict(price=80,discount_pct=0),dict(price=90,discount_pct=10))["discount_change"] is None
