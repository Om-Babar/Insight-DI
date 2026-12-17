from unittest.mock import patch
import httpx
import pytest
from app.competitive_summary import summarize, facts


@pytest.mark.parametrize("answer,finish", [("Try INR 999","stop"),("Partial","length"),("","stop")])
def test_reject_bad_output(answer,finish):
    with patch("pathlib.Path.read_text",return_value="fake"), patch("pathlib.Path.is_file",return_value=True), patch("httpx.post") as post:
        post.return_value.json.return_value={"choices":[{"finish_reason":finish,"message":{"content":answer}}]}
        assert summarize({"watched":3},"verified")["text"]=="verified"


def test_outage():
    with patch("pathlib.Path.read_text",return_value="fake"), patch("pathlib.Path.is_file",return_value=True), patch("httpx.post",side_effect=httpx.TimeoutException("timeout")):
        assert summarize({},"local")["source"]=="Calculated summary"


def test_evidence():
    item=dict(match="Similar",price_band="Within range",platform="amazon",product_url="private",scraped_at="2026",change=-10,discount_change=None)
    row=dict(name="confidential",offers=[item],analysis={"similar":None},pricing={"similar":dict(action="Wait",opportunity=None)})
    payload,local=facts([row,row],"similar",20)
    assert payload["change"]["down"]==1 and payload["discount_change"]["paired_listings"]==0
    assert "private" not in str(payload) and "confidential" not in str(payload)
    assert "repeat readings" in local
