import json
from unittest.mock import patch
import httpx
import pytest
from app.services.rca_summary import summarize

REPORT = dict(adjustment=-80, reasons=dict(actual=100, expected=200, promotions=["private"],
    factors=[dict(name="Fulfilled orders",before=20,after=18,impact=-20)]),
    model=dict(factors=[dict(name="units",impact=-50)]))


@pytest.mark.parametrize("reply", [None, "bad", "Dropped by 99%", "Orders declined."])
def test_summary(reply):
    with patch("app.services.rca_summary.Path.read_text",return_value="test"), patch("httpx.post") as post:
        if reply is None:
            post.side_effect = httpx.TimeoutException("timeout")
        else:
            content = json.dumps(dict(business=reply,model="Units contributed.",actions=["Check orders","Check units"]))
            post.return_value.json.return_value = {"choices":[dict(finish_reason="stop",
                message=dict(content="{" if reply=="bad" else content))]}
        result = summarize(REPORT)
        payload = post.call_args.kwargs["json"]["messages"][1]["content"]
        assert "private" not in payload and "units" in payload and "Fulfilled orders" in payload
        assert result["source"] == ("Groq" if reply=="Orders declined." else "Calculated summary")
        assert len(result["actions"]) == 2
