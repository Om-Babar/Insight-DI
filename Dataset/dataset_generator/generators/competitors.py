"""Competitor intelligence generator module for InsightDI.

Simulates synthetic competitor pricing, discounts, ratings, and availability over time.
Provides data to evaluate relative price position and market elasticity.
"""

from typing import List, Dict, Any
import datetime
import numpy as np
import pandas as pd

from dataset_generator.config.parameters import DatasetConfig


def generate_competitors(
    config: DatasetConfig,
    products_df: pd.DataFrame,
    promotions_df: pd.DataFrame,
    rng: np.random.Generator
) -> pd.DataFrame:
    """Generate synthetic competitor observations across products and dates.
    
    Args:
        config: DatasetConfig instance.
        products_df: Generated products DataFrame.
        promotions_df: Generated promotions DataFrame.
        rng: Deterministic numpy random generator.
        
    Returns:
        pd.DataFrame containing competitors table.
    """
    start_dt = datetime.date.fromisoformat(config.start_date)
    end_dt = datetime.date.fromisoformat(config.end_date)
    total_days = (end_dt - start_dt).days + 1
    
    # We record competitor observations periodically (e.g., every 7 days across products,
    # plus additional observations during major festival promotions)
    sample_dates = set()
    for d in range(0, total_days, 7):
        sample_dates.add(start_dt + datetime.timedelta(days=d))
        
    # Add festival promotion dates to capture competitive reactions
    for _, promo in promotions_df.iterrows():
        p_start = datetime.date.fromisoformat(promo["start_date"])
        p_end = datetime.date.fromisoformat(promo["end_date"])
        cur = p_start
        while cur <= p_end:
            sample_dates.add(cur)
            cur += datetime.timedelta(days=2)
            
    sorted_dates = sorted(list(sample_dates))
    
    records = []
    comp_counter = 1
    
    # Pre-select competitor pool for each product to maintain continuity
    product_competitor_map = {}
    for _, prod in products_df.iterrows():
        p_id = prod["product_id"]
        comps = rng.choice(config.competitor_names, size=config.competitors_per_product, replace=False)
        product_competitor_map[p_id] = comps
        
    for cur_date in sorted_dates:
        cur_date_str = cur_date.isoformat()
        
        # Check if date is in any promotion window
        is_promo_period = any(
            promo["start_date"] <= cur_date_str <= promo["end_date"]
            for _, promo in promotions_df.iterrows()
        )
        
        for _, prod in products_df.iterrows():
            p_id = prod["product_id"]
            our_selling_price = float(prod["selling_price"])
            our_rating = float(prod["rating"])
            
            for comp_name in product_competitor_map[p_id]:
                # Competitor price varies around our selling price
                price_ratio = float(rng.uniform(
                    config.competitor_price_ratio_range[0],
                    config.competitor_price_ratio_range[1]
                ))
                comp_price = round(our_selling_price * price_ratio, 2)
                
                # Competitor discounts increase during promotional periods
                if is_promo_period:
                    comp_discount = round(float(rng.uniform(10.0, 35.0)), 1)
                else:
                    # 40% chance of small routine discount
                    comp_discount = round(float(rng.uniform(0.0, 15.0)), 1) if rng.random() < 0.40 else 0.0
                    
                # Competitor rating (stable around market average)
                comp_rating = round(float(np.clip(rng.normal(our_rating, 0.3), 1.5, 5.0)), 1)
                
                # Stock availability (approx 92% available)
                availability = "In Stock" if rng.random() < 0.92 else "Out of Stock"
                
                records.append({
                    "competitor_id": f"COMP{comp_counter:06d}",
                    "date": cur_date_str,
                    "product_id": p_id,
                    "competitor_name": comp_name,
                    "competitor_price": comp_price,
                    "competitor_discount": comp_discount,
                    "competitor_rating": comp_rating,
                    "availability": availability,
                })
                comp_counter += 1
                
    df = pd.DataFrame(records)
    return df
