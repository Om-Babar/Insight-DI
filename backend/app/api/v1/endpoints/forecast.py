from datetime import date
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.schemas.common import APIResponse
from app.schemas.forecast import (
    CustomerSegmentationResponse,
    RevenueForecastRequest,
    RevenueForecastResponse,
    ModelBenchmarkComparison,
)
from app.services.forecast_service import ForecastService

router = APIRouter()


@router.get("/segmentation", response_model=APIResponse[CustomerSegmentationResponse], summary="Customer behavioral cohorts (K-Means)")
def get_customer_segmentation(
    k: int = Query(4, ge=2, le=8), db: Session = Depends(get_db)
):
    """Run K-Means clustering on RFM features and return customer persona profiles with silhouette score."""
    result = ForecastService.run_customer_segmentation(db, k=k)
    return APIResponse(
        success=True,
        message=f"K-Means clustering completed successfully for {result.total_customers} customers. Silhouette Score: {result.silhouette_score}.",
        data=result,
    )


@router.post("/revenue", response_model=APIResponse[RevenueForecastResponse], summary="Multi-day revenue forecasting (XGBoost / Random Forest)")
def forecast_revenue(
    payload: RevenueForecastRequest, db: Session = Depends(get_db)
):
    """Generate predictive daily revenue forecast for a configurable horizon (7 to 90 days) with confidence intervals."""
    if payload.model_type == "simulation":
        from app.services.adaptive import simulation
        return APIResponse(success=True, message="2024 simulation", data=simulation(payload.horizon_days, payload.festival_scenario))
    if payload.model_type == "adaptive":
        from app.services.adaptive import from_database
        return APIResponse(success=True, message="Adaptive forecast generated",
                           data=from_database(db, payload.horizon_days, payload.as_of, payload.festival_scenario))
    result = ForecastService.forecast_revenue(
        db, horizon_days=payload.horizon_days, model_type=payload.model_type
    )
    return APIResponse(
        success=True,
        message=f"Revenue forecast generated successfully for {payload.horizon_days} days using {result.model_name}.",
        data=result,
    )


@router.get("/timeseries", response_model=APIResponse[RevenueForecastResponse], summary="Time-series baseline forecast (ARIMA)")
def get_timeseries_forecast(
    horizon: int = Query(30, ge=7, le=90), db: Session = Depends(get_db)
):
    """Generate time-series projections using the ARIMA sequential model."""
    result = ForecastService.forecast_revenue(
        db, horizon_days=horizon, model_type="arima"
    )
    return APIResponse(
        success=True,
        message=f"ARIMA time-series forecast generated for {horizon} days.",
        data=result,
    )


@router.get("/benchmarks", response_model=APIResponse[ModelBenchmarkComparison], summary="Model performance benchmark comparison")
def get_model_benchmarks(db: Session = Depends(get_db)):
    """Compare R2, MAE, and RMSE across XGBoost, Random Forest, and ARIMA models on holdout evaluation."""
    result = ForecastService.get_benchmark_comparison(db)
    return APIResponse(
        success=True,
        message=f"Model evaluation comparison completed. Recommended: {result.recommended_model}.",
        data=result,
    )


@router.get("/monthly")
def monthly_forecast(months: int = Query(6, ge=1, le=12), as_of: date | None = None,
                     snapshot: bool = False, scenario: bool = True, db: Session = Depends(get_db)):
    from app.services.adaptive import from_database, simulation
    result = (simulation(90,scenario,months) if snapshot else
              from_database(db,90,as_of,scenario,months))
    return {"data": result}


@router.post("/explanation")
def summarize_forecast(period: int, selected: str = "", db: Session = Depends(get_db)):
    """Send only aggregated model contributions to Groq, never raw orders."""
    import os
    import json
    import httpx
    from fastapi import HTTPException
    from app.services.adaptive import from_database
    if period not in (7,30,90,6,12):
        raise HTTPException(422,"Unsupported forecast period")
    from pathlib import Path
    secret = Path("/run/insightdi/groq.key")
    key = secret.read_text().strip() if secret.is_file() else os.getenv("GROQ_API_KEY")
    if not key:
        return {"data":{"source":"local"}}
    monthly = period in (6,12)
    forecast = from_database(db,90 if monthly else period,scenario=True,months=period if monthly else 0)
    rows = forecast["rows" if monthly else "forecast"]
    if selected:
        rows = [r for r in rows if str(r["month" if monthly else "date"])==selected]
    if not rows:
        raise HTTPException(422,"Unknown forecast date")
    def aggregate(field):
        return {k:round(sum(r[field].get(k,0) for r in rows),2)
                for k in sorted({k for r in rows for k in r[field]})}
    factors = aggregate("contributions")
    payload = dict(period=selected or str(period)+(" months" if monthly else " days"),
                   planning_estimate=monthly,total_inr=round(sum(factors.values()),2),
                   factors_inr=factors,promotion_breakdown_inr=aggregate("festivals"))
    try:
        result = httpx.post("https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization":"Bearer "+key},timeout=25,
            json={"model":os.getenv("GROQ_MODEL","openai/gpt-oss-120b"),
                  "temperature":0,"reasoning_effort":"low","max_completion_tokens":1024,"messages":[
                {"role":"system","content":"Explain this model forecast in two plain English sentences. Highlight the largest non-baseline drivers and estimated festival effects. Use only supplied INR figures. Festival amounts are already included in Promotions. No causal claims, advice or invented events. Use Indian rupees in lakh or crore. Mention provisional estimates only when planning_estimate is true."},
                {"role":"user","content":json.dumps(payload)}]})
        result.raise_for_status()
        summary = result.json()["choices"][0]["message"]["content"].strip()
        if summary:
            return {"data":{"source":"Groq","text":summary}}
    except (httpx.HTTPError,ValueError,KeyError,IndexError,AttributeError,TypeError):
        pass
    return {"data":{"source":"unavailable"}}
