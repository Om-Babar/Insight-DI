from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.schemas.common import APIResponse
from app.schemas.competitors import (
    ScrapeRequest,
    FullScrapeResponse,
    PriceBenchmarkResponse,
    CompetitorTrendsResponse,
    CompetitorAlertsResponse,
    CIDashboardResponse,
)
from app.services.competitor_service import CompetitorService

from app.watch import router as watch_router
router = APIRouter()
router.include_router(watch_router)
from app.competitive_summary import router as summary_router
router.include_router(summary_router)


@router.get(
    "/intelligence",
    response_model=APIResponse[CIDashboardResponse],
    summary="Full Competitive Intelligence dashboard data",
)
def get_competitive_intelligence(
    limit: int = Query(50, ge=1, le=200, description="Max products to return."),
    db: Session = Depends(get_db),
):
    """
    Returns full Competitive Intelligence data:
      - Overview metrics (Products Monitored, Price Alerts, Priced Above Competitors, Availability Changes)
      - Marketplace status cards (Amazon.in & Flipkart)
      - Product comparison table records with listings and historical Recharts series
      - Actionable alerts & evidence-based business insights
    """
    result = CompetitorService.get_ci_dashboard(db, limit=limit)
    return APIResponse(
        success=True,
        message=f"Competitive Intelligence loaded ({result.overview.products_monitored} products monitored).",
        data=result,
    )



@router.post(
    "/scrape",
    response_model=APIResponse[FullScrapeResponse],
    summary="Trigger live competitor scrape (Amazon & Flipkart)",
)
def scrape_competitors(
    payload: ScrapeRequest,
    db: Session = Depends(get_db),
):
    """Collect marketplace snapshots independently from simulation data."""
    result = CompetitorService.run_live_scrape(db, payload)
    return APIResponse(
        success=True,
        message=f"Scraped {result.total_items_scraped} items across {', '.join(result.platforms_scraped)}. "
                f"Matched {result.matched_to_catalog} items to internal catalog.",
        data=result,
    )


@router.get(
    "/benchmark",
    response_model=APIResponse[PriceBenchmarkResponse],
    summary="Price comparison benchmark matrix",
)
def get_price_benchmark(
    category: Optional[str] = Query(None, description="Filter by product category."),
    limit: int = Query(50, ge=1, le=200, description="Max products to compare."),
    db: Session = Depends(get_db),
):
    """
    Generate a side-by-side price comparison matrix between your internal catalog
    and the latest Amazon/Flipkart competitor observations. Returns competitive
    position classification (UNDERCUT / OVERPRICED / COMPETITIVE) for each product.
    """
    result = CompetitorService.get_price_benchmark(db, category=category, limit=limit)
    return APIResponse(
        success=True,
        message=f"Benchmarked {result.total_products_compared} products: "
                f"{result.undercut_count} undercut, {result.overpriced_count} overpriced, "
                f"{result.competitive_count} competitive.",
        data=result,
    )


@router.get(
    "/trends",
    response_model=APIResponse[CompetitorTrendsResponse],
    summary="Historical competitor pricing trends",
)
def get_competitor_trends(
    product_id: Optional[str] = Query(None, description="Filter by product ID."),
    competitor_name: Optional[str] = Query(None, description="Filter by competitor name."),
    limit: int = Query(20, ge=1, le=100, description="Max products to return."),
    db: Session = Depends(get_db),
):
    """
    Retrieve historical competitor pricing trends from the competitors warehouse table.
    Includes price volatility, min/max/avg competitor prices, and gap analysis over time.
    """
    result = CompetitorService.get_competitor_trends(
        db, product_id=product_id, competitor_name=competitor_name, limit=limit
    )
    return APIResponse(
        success=True,
        message=f"Retrieved {result.total_observations} observations across {result.total_products} products.",
        data=result,
    )


@router.get(
    "/alerts",
    response_model=APIResponse[CompetitorAlertsResponse],
    summary="Competitive intelligence alerts",
)
def get_competitor_alerts(db: Session = Depends(get_db)):
    """
    Generate actionable competitive intelligence alerts by analyzing latest competitor data.
    Alert types: PRICE_UNDERCUT, STOCK_OPPORTUNITY, NEW_DISCOUNT.
    """
    result = CompetitorService.generate_alerts(db)
    return APIResponse(
        success=True,
        message=f"Generated {result.total_alerts} alerts ({result.high_priority} high-priority).",
        data=result,
    )

@router.get("/observations")
def observations(db: Session = Depends(get_db)):
    from app.services.marketplace import recent
    from app.services.competitor_service import ApifyClient
    return {"data": {"configured": ApifyClient.is_configured(), "items": recent(db)}}
