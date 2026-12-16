"""Central configuration parameters for InsightDI synthetic dataset generation.

All parameters (sizes, date ranges, seeds, distribution weights, thresholds)
are fully configurable and can be overridden via CLI arguments or custom configs.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Tuple
from datetime import date


@dataclass
class DatasetConfig:
    # Reproducibility
    random_seed: int = 42
    generator_version: str = "v0.1.0-prototype"

    # Dataset Scale
    num_customers: int = 100
    num_products: int = 50
    num_orders: int = 1000

    # Temporal Coverage
    start_date: str = "2024-01-01"
    end_date: str = "2024-12-31"

    # Customer Demographics & Segment Proportions (Assumed Indian e-commerce SME mix)
    customer_segments: Dict[str, float] = field(default_factory=lambda: {
        "Budget / Price Sensitive": 0.35,
        "Regular": 0.30,
        "Loyal": 0.15,
        "Occasional": 0.12,
        "High Value": 0.08,
    })

    age_groups: Dict[str, float] = field(default_factory=lambda: {
        "18-24": 0.28,
        "25-34": 0.42,
        "35-44": 0.18,
        "45-54": 0.08,
        "55+": 0.04,
    })

    gender_distribution: Dict[str, float] = field(default_factory=lambda: {
        "Male": 0.52,
        "Female": 0.46,
        "Other / Prefer not to say": 0.02,
    })

    payment_methods: Dict[str, float] = field(default_factory=lambda: {
        "UPI": 0.55,
        "Card": 0.20,
        "Cash on Delivery": 0.15,
        "Net Banking": 0.06,
        "Wallet": 0.04,
    })

    loyalty_status_distribution: Dict[str, float] = field(default_factory=lambda: {
        "Bronze": 0.60,
        "Silver": 0.25,
        "Gold": 0.12,
        "Platinum": 0.03,
    })

    # Sales Channels
    sales_channels: Dict[str, float] = field(default_factory=lambda: {
        "Direct Website": 0.50,
        "Mobile App": 0.38,
        "Social Commerce": 0.12,
    })

    # Order Status Proportions (Realistic e-commerce rates)
    order_status_distribution: Dict[str, float] = field(default_factory=lambda: {
        "Delivered": 0.82,
        "Returned": 0.07,
        "Cancelled": 0.08,
        "Pending": 0.03,
    })

    # Return & Refund Rules
    return_window_days_min: int = 2
    return_window_days_max: int = 14
    refund_rate: float = 1.0  # 100% full refund on return

    # Marketing Channels & Baseline Funnel Expectations
    # spend -> impressions (CPM) -> clicks (CTR) -> conversions (CR)
    marketing_channels: List[str] = field(default_factory=lambda: [
        "Search", "Social Media", "Email", "Display", "Affiliate"
    ])
    
    marketing_daily_spend_range: Dict[str, Tuple[float, float]] = field(default_factory=lambda: {
        "Search": (800.0, 3500.0),
        "Social Media": (1000.0, 4500.0),
        "Email": (200.0, 800.0),
        "Display": (400.0, 1500.0),
        "Affiliate": (300.0, 1200.0),
    })

    # Competitor Simulation
    competitors_per_product: int = 3
    competitor_names: List[str] = field(default_factory=lambda: [
        "BharatRetail Online", "IndiCart Direct", "Vikas Commerce", "E-Desi Bazaar"
    ])
    competitor_price_ratio_range: Tuple[float, float] = (0.85, 1.20)  # Competitor price / Our price

    # Business Constraints
    max_discount_pct: float = 70.0  # Business upper bound on promo discounts
    min_order_items: int = 1
    max_order_items: int = 4

    # Validation Thresholds (Configurable)
    # Hard Gates: Schema, Referential Integrity, Business Rules (Must be 100% compliant)
    strict_schema_validation: bool = True
    strict_referential_integrity: bool = True
    strict_business_rules: bool = True

    # Advisory Statistical & Utility Thresholds
    min_ks_pvalue: float = 0.01          # Kolmogorov-Smirnov p-value threshold
    min_r2_utility: float = 0.15          # Forecast model baseline R2 score
    min_festival_lift_ratio: float = 1.15 # Festival period sales / normal period sales
