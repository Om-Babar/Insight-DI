"""Central Demand Simulation Engine for InsightDI.

Connects:
- Baseline product demand
- Seasonality & verified Indian festival calendar
- Promotion discounts
- Competitor relative price position (price elasticity)
- Marketing activity (traffic & awareness lift)
- Customer segment behavioral propensities
- Stochastic noise & daily variation
"""

from typing import Dict, Any, List, Tuple
import datetime
import numpy as np
import pandas as pd

from dataset_generator.config.parameters import DatasetConfig
from dataset_generator.config.categories import PRODUCT_CATEGORIES
from dataset_generator.config.festivals import VERIFIED_FESTIVAL_CALENDAR_2024


class DemandEngine:
    """Central engine to compute dynamic demand weights across products, dates, and customers."""

    def __init__(
        self,
        config: DatasetConfig,
        products_df: pd.DataFrame,
        promotions_df: pd.DataFrame,
        competitors_df: pd.DataFrame,
        marketing_df: pd.DataFrame,
        rng: np.random.Generator
    ):
        self.config = config
        self.products_df = products_df
        self.promotions_df = promotions_df
        self.competitors_df = competitors_df
        self.marketing_df = marketing_df
        self.rng = rng
        
        # Pre-process festival calendar lookup by date
        self.festival_by_date = {}
        for fest in VERIFIED_FESTIVAL_CALENDAR_2024:
            s_dt = datetime.date.fromisoformat(fest["sale_start"])
            e_dt = datetime.date.fromisoformat(fest["sale_end"])
            cur = s_dt
            while cur <= e_dt:
                self.festival_by_date[cur.isoformat()] = fest
                cur += datetime.timedelta(days=1)
                
        # Pre-process marketing aggregate spend & conversions by date
        mkt_grouped = marketing_df.groupby("date").agg({
            "spend": "sum",
            "conversions": "sum"
        }).reset_index()
        self.marketing_by_date = {
            row["date"]: (row["spend"], row["conversions"])
            for _, row in mkt_grouped.iterrows()
        }
        
        # Pre-process average competitor net price by (product_id, date)
        # Using effective competitor price: price * (1 - discount/100)
        comps_copy = competitors_df.copy()
        comps_copy["effective_price"] = comps_copy["competitor_price"] * (1 - comps_copy["competitor_discount"] / 100)
        # Only consider in-stock competitor offers
        comps_in_stock = comps_copy[comps_copy["availability"] == "In Stock"]
        comp_grouped = comps_in_stock.groupby(["product_id", "date"])["effective_price"].mean().to_dict()
        self.competitor_price_lookup = comp_grouped
        
        # Find latest available competitor price for dates without direct sample
        self.product_base_comp_price = {}
        for p_id in products_df["product_id"]:
            # fallback: average across all observations for this product
            prod_comps = comps_copy[comps_copy["product_id"] == p_id]
            if not prod_comps.empty:
                self.product_base_comp_price[p_id] = prod_comps["effective_price"].mean()
            else:
                p_selling = float(products_df[products_df["product_id"] == p_id]["selling_price"].iloc[0])
                self.product_base_comp_price[p_id] = p_selling

    def get_date_seasonality_factor(self, cur_date: datetime.date) -> float:
        """Calculate seasonality multiplier based on festival calendar, day of week, and month."""
        date_str = cur_date.isoformat()
        multiplier = 1.0
        
        # 1. Festival boost
        if date_str in self.festival_by_date:
            fest = self.festival_by_date[date_str]
            multiplier *= fest["demand_multiplier"]
            
        # 2. Weekend boost (Saturday / Sunday)
        if cur_date.weekday() in (5, 6):
            multiplier *= 1.20
        elif cur_date.weekday() in (1, 2):  # Tue / Wed slight dip
            multiplier *= 0.95
            
        # 3. Quarter seasonality (Q4: Oct-Dec is festive shopping quarter in India)
        month = cur_date.month
        if month in (10, 11, 12):
            multiplier *= 1.25
        elif month in (1, 2):
            multiplier *= 0.90
            
        return multiplier

    def get_active_promotion(self, date_str: str) -> Tuple[Any, float]:
        """Find active promotion for date, returning (promotion_id or None, discount_pct)."""
        active = self.promotions_df[
            (self.promotions_df["start_date"] <= date_str) &
            (self.promotions_df["end_date"] >= date_str)
        ]
        if not active.empty:
            best_promo = active.sort_values(by="discount_pct", ascending=False).iloc[0]
            return best_promo["promotion_id"], float(best_promo["discount_pct"])
        return None, 0.0

    def get_marketing_lift(self, date_str: str) -> float:
        """Calculate marketing traffic & awareness lift factor on date."""
        if date_str in self.marketing_by_date:
            spend, _ = self.marketing_by_date[date_str]
            # Baseline daily spend ~3,000 INR; lift scales logarithmically
            norm_spend = max(1.0, spend / 3000.0)
            lift = 1.0 + 0.18 * np.log1p(norm_spend)
            return float(np.clip(lift, 0.90, 1.45))
        return 1.0

    def compute_daily_product_demand_weights(
        self,
        cur_date: datetime.date,
        promo_discount_pct: float
    ) -> np.ndarray:
        """Compute relative demand weights for each product on a specific date.
        
        Incorporates:
        - Base category demand lambda
        - Product rating
        - Promotion discount
        - Competitor relative price position
        - Stochastic variation
        """
        date_str = cur_date.isoformat()
        weights = []
        
        for _, prod in self.products_df.iterrows():
            p_id = prod["product_id"]
            cat_name = prod["category"]
            cat_info = PRODUCT_CATEGORIES[cat_name]
            
            # Base category lambda
            base_lambda = cat_info["base_daily_demand_lambda"]
            
            # Rating factor: higher rating = higher customer preference
            rating = float(prod["rating"])
            rating_factor = (rating / 4.0) ** 1.3
            
            # Promotion effect on this product
            # If promo active, demand lifts non-linearly with discount
            promo_lift = 1.0 + (promo_discount_pct / 100.0) * 1.6 if promo_discount_pct > 0 else 1.0
            
            # Competitor relative price effect (User modification #4)
            our_eff_price = float(prod["selling_price"]) * (1.0 - promo_discount_pct / 100.0)
            comp_eff_price = self.competitor_price_lookup.get(
                (p_id, date_str),
                self.product_base_comp_price.get(p_id, our_eff_price)
            )
            
            # Price Ratio: Our Price / Competitor Price
            # If ratio < 1.0, our product is more attractive
            price_ratio = our_eff_price / max(1.0, comp_eff_price)
            elasticity = cat_info["price_elasticity"]  # negative value e.g. -1.35
            # Competitive response: (price_ratio)^elasticity
            # E.g. ratio = 0.85, elasticity = -1.35 -> (0.85)^-1.35 = 1.24x demand boost
            # E.g. ratio = 1.15, elasticity = -1.35 -> (1.15)^-1.35 = 0.83x demand drop
            comp_factor = float(np.clip(price_ratio ** elasticity, 0.40, 2.50))
            
            # Product-specific stochastic noise
            noise = float(np.exp(self.rng.normal(0, 0.12)))
            
            combined_weight = base_lambda * rating_factor * promo_lift * comp_factor * noise
            weights.append(max(0.01, combined_weight))
            
        weights_arr = np.array(weights)
        return weights_arr / np.sum(weights_arr)

    def get_customer_purchase_propensity(
        self,
        customer_segment: str,
        promo_discount_pct: float,
        is_festival: bool
    ) -> float:
        """Compute relative purchasing probability for a customer given segment and context."""
        base_propensity = {
            "Budget / Price Sensitive": 0.8,
            "Regular": 1.0,
            "Loyal": 1.6,
            "Occasional": 0.5,
            "High Value": 1.8,
        }.get(customer_segment, 1.0)
        
        # Budget segment surges during discounts and festivals
        if customer_segment == "Budget / Price Sensitive":
            if promo_discount_pct > 15.0 or is_festival:
                base_propensity *= 2.2
            else:
                base_propensity *= 0.65
                
        # Occasional customers primarily buy during festivals
        if customer_segment == "Occasional":
            if is_festival:
                base_propensity *= 2.8
            else:
                base_propensity *= 0.45
                
        # Loyal customers are steady buyers
        if customer_segment == "Loyal":
            base_propensity *= 1.15
            
        return base_propensity
