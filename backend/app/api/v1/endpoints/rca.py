from datetime import date
from typing import Optional, Union
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.schemas.common import APIResponse
from app.schemas.rca import RCAResult, SHAPExplanationResponse, ComprehensiveRCAResponse
from app.services.rca_service import RCAService, TreeSHAPService

router = APIRouter()


@router.get("/diagnose", response_model=APIResponse[ComprehensiveRCAResponse])
def run_root_cause_analysis(
    metric: str = Query("revenue", description="Target KPI metric to analyze: revenue, order_count, aov, gross_profit, return_rate"),
    period: str = Query("30d", description="Analysis period: 7d, 30d, 90d, custom"),
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD) for custom period"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD) for custom period"),
    target_date: Optional[str] = Query(None, description="Legacy reference ISO date"),
    lookback_days: Optional[int] = Query(None, description="Legacy window size in days"),
    filter_product_id: Optional[str] = Query(None, description="Filter by product SKU/ID"),
    filter_category: Optional[str] = Query(None, description="Filter by category"),
    filter_channel: Optional[str] = Query(None, description="Filter by sales channel"),
    filter_segment: Optional[str] = Query(None, description="Filter by customer segment"),
    db: Session = Depends(get_db),
):
    """Measured period comparison and order-cohort reconciliation."""
    try:
        result = RCAService.run_root_cause_analysis(
            db=db,
            metric=metric,
            target_date=target_date,
            lookback_days=lookback_days,
            period=period,
            start_date=start_date,
            end_date=end_date,
            filter_product_id=filter_product_id,
            filter_category=filter_category,
            filter_channel=filter_channel,
            filter_segment=filter_segment,
        )
        return APIResponse(
            success=True,
            message=f"Root cause analysis completed for {metric}.",
            data=result,
        )
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RCA evaluation failed: {str(e)}")


@router.get("/explain", response_model=APIResponse[SHAPExplanationResponse])
def get_shap_forecast_explanation(
    target_date: Optional[str] = Query(None, description="Date (YYYY-MM-DD) to generate local TreeSHAP attribution waterfall for"),
    db: Session = Depends(get_db),
):
    """
    Generate TreeSHAP explainability attributions for XGBoost revenue forecasts.
    Returns:
      - Global feature importance (mean absolute SHAP)
      - Instance waterfall contributions (positive/negative impact on predicted revenue)
      - Baseline expected value vs final prediction
    """
    try:
        explanation = TreeSHAPService.explain_xgboost_forecast(db=db, target_date=target_date)
        return APIResponse(
            success=True,
            message="TreeSHAP explanations computed successfully.",
            data=explanation,
        )
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TreeSHAP calculation failed: {str(e)}")

@router.get("/options")
def options(db: Session = Depends(get_db)):
    from sqlalchemy import text
    return {key:list(db.scalars(text(f"SELECT DISTINCT {column} FROM {table} WHERE {column} IS NOT NULL AND {column}<>'' ORDER BY 1")))
            for key,column,table in [("categories","category","products"),("channels","channel","orders"),
                                     ("segments","customer_segment","customers")]}

@router.get("/discovery")
def discovery(day: date, metric: str = "revenue", filter_product_id: Optional[str] = None,
              filter_category: Optional[str] = None, filter_channel: Optional[str] = None,
              filter_segment: Optional[str] = None, drill: Optional[str] = None,
              key: Optional[str] = None, db: Session = Depends(get_db)):
    from app.services.rca_discovery import discover
    filters = dict(product_id=filter_product_id, category=filter_category,
                   channel=filter_channel, customer_segment=filter_segment)
    try:
        return {"data": discover(db, day, metric, filters, drill, key)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/summary")
def sales_summary(day: date, db: Session = Depends(get_db)):
    from app.services.rca_discovery import discover
    from app.services.rca_summary import summarize
    try:
        report = discover(db, day, "revenue", {})
        if not report.get("reasons") or not report.get("model"):
            raise ValueError("Both business and model evidence are required.")
        db.rollback()  # Release the read transaction before external inference.
        return {"data": summarize(report)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
