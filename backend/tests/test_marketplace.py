"""Offline checks. No Apify runs or warehouse writes."""
from unittest.mock import patch
import httpx
from app.services.competitor_service import ApifyClient
from app.services.marketplace import fetch


def test_flipkart_response():
    record = dict(title="Earbuds", price=799, original_price=999, review_count=0,
                  listing_id="abc", url="https://www.flipkart.com/test", is_available=False)
    with patch.object(ApifyClient, "token", return_value="test"), patch(
        "httpx.post", return_value=httpx.Response(201, json=[record, record])
    ) as post:
        result = fetch(ApifyClient, "flipkart", "earbuds", 2)
    assert post.call_args.kwargs["json"]["results_wanted"] == 2
    assert "token=" not in post.call_args.args[0]
    assert result.items_found == 1
    assert result.results[0].review_count == 0
    assert result.results[0].stock_status == "Out of Stock"


def test_amazon_optional_fields():
    row = dict(title="Earbuds", asin="ABC", price={"value": 799, "currency": "INR"},
               seller={"name": "Store"}, shippingPrice={"value": 0})
    item = ApifyClient.normalize_item(row, "amazon")
    assert item.delivery_charge == 0 and item.seller == "Store"
    assert item.stock_status == "Unknown" and item.rating is None
    row["price"]["currency"] = "USD"
    assert ApifyClient.normalize_item(row, "amazon") is None


def test_failed_run_has_no_fabricated_results():
    with patch.object(ApifyClient, "token", return_value="test"), patch(
        "httpx.post", return_value=httpx.Response(403)
    ):
        result = fetch(ApifyClient, "amazon", "earbuds", 2)
    assert result.items_found == 0 and "403" in result.error
