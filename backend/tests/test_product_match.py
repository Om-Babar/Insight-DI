from types import SimpleNamespace
import pytest
from app.product_match import compare


@pytest.mark.parametrize("title,brand,label", [
    ("Samsung Galaxy S24 128 GB", "Samsung", "Exact match"),
    ("SAMSUNG Galaxy S-24 128GB", "Samsung", "Exact match"),
    ("Samsung Galaxy S24 Ultra 128GB", "Samsung", "Similar"),
    ("Samsung Galaxy S24 256GB", "Samsung", "Similar"),
    ("Samsung Galaxy S24", "Samsung", "Similar"),
    ("Samsung Galaxy S24+ 128GB", "Samsung", "Similar"),
    ("Samsung Galaxy S24 128GB", None, "Similar"),
    ("Samsung Galaxy S24 128GB", "Other", "Similar"),
    ("Case for Samsung Galaxy S24 128GB", "Samsung", None),
    ("Samsung Galaxy S25 128GB", "Samsung", "Similar"),
    ("Sony Wireless Earbuds", "Sony", None),
])
def test_identity(title,brand,label):
    p = SimpleNamespace(name="Samsung Galaxy S24 128GB",term="smartphone",price=40000,tolerance=25)
    result = compare(p, dict(product_title=title,brand=brand,price=40000))
    assert (result and result["match"]) == label


@pytest.mark.parametrize("title,brand,price,label,band", [
    ("Mivi DuoPods Echo","Mivi",1500,"Exact match","Outside range"),
    ("Mivi DuoPods Echo Pro","Mivi",749,"Similar","Within range"),
    ("Mivi DuoPods Flex","Mivi",749,"Similar","Within range"),
    ("Noise Wireless Earbuds","Noise",936.25,"Similar","Within range"),
    ("Noise Wireless Earbuds","Noise",937,"Similar","Outside range"),
])
def test_price(title,brand,price,label,band):
    p = SimpleNamespace(name="Mivi DuoPods Echo",term="wireless earbuds",price=749,tolerance=25)
    result = compare(p, dict(product_title=title,brand=brand,price=price))
    assert (result["match"],result["price_band"]) == (label,band)
