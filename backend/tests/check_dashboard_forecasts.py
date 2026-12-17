"""Read-only smoke test. Run against a local API with 90+ days of sales history."""
import base64
import json
from math import isclose
from urllib.request import Request, urlopen


def call(path, **payload):
    body = json.dumps(payload).encode() if payload else None
    request = Request("http://localhost:8000/api/v1/" + path, body, {"Content-Type": "application/json"})
    with urlopen(request, timeout=60) as response:
        return json.load(response)["data"]


def check_forecasts():
    history = call("overview/summary")["revenue_trend"]
    for days in (7, 30, 90):
        result = call("forecast/revenue", horizon_days=days, model_type="adaptive", festival_scenario=True)
        amount = result["total_projected_revenue"]
        assert history[-1]["date"] == result["latest_actual_date"]
        assert isclose(history[-1]["actual"], result["historical_points"][-1]["actual"])
        assert len(result["forecast"]) == days
        assert isclose(sum(p["predicted_value"] for p in result["forecast"]), amount, abs_tol=0.01)
        reply = call("chatbot/query", message=f"Forecast sales for {days} days")
        assert f"{amount:,.2f}" in reply["reply"]
        bundle = call("chatbot/report/generate", format="bundle", forecast_only=True, horizon_days=days)
        assert bundle["report"]["revenue_forecast_summary"]["total_projected_revenue"] == amount
        assert str(amount) in bundle["csv"]
        assert base64.b64decode(bundle["pdf"]).startswith(b"%PDF")
        print(days, "days OK")
    for months in (6, 12):
        amount = call(f"forecast/monthly?months={months}&scenario=true")["total"]
        reply = call("chatbot/query", message=f"Forecast sales for {months} months")
        assert f"{amount:,.2f}" in reply["reply"]
        print(months, "months OK")


if __name__ == "__main__":
    check_forecasts()
