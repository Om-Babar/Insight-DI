"""Promotion generator module for InsightDI.

Generates verified festival campaigns, seasonal events, and promotional discount windows.
"""

from typing import List, Dict, Any
import numpy as np
import pandas as pd

from dataset_generator.config.parameters import DatasetConfig
from dataset_generator.config.festivals import campaign_calendar


def generate_promotions(config: DatasetConfig, rng: np.random.Generator) -> pd.DataFrame:
    """Generate promotions table based on verified festival calendar and seasonal events.
    
    Args:
        config: DatasetConfig instance.
        rng: Deterministic numpy random generator.
        
    Returns:
        pd.DataFrame containing promotions table.
    """
    records = []
    promo_counter = 1
    
    # 1. Main verified festival sales
    for fest in campaign_calendar(config):
        # Check if festival falls within configured date range
        if fest["sale_start"] >= config.start_date and fest["sale_end"] <= config.end_date:
            # Vary discount slightly around default within bounds
            disc = float(fest["default_discount_pct"] + rng.uniform(-3.0, 5.0))
            disc = round(min(config.max_discount_pct, max(5.0, disc)), 1)
            
            records.append({
                "promotion_id": f"PROM{promo_counter:03d}",
                "promotion_name": fest["festival_name"],
                "start_date": fest["sale_start"],
                "end_date": fest["sale_end"],
                "discount_pct": disc,
                "promotion_type": fest["promotion_type"],
                "festival": fest["festival_key"],
            })
            promo_counter += 1
            
    # 2. Add periodic weekend / mid-season flash sales
    # E.g., Summer Clearance in June, Monsoon Blitz in July
    seasonal_specials = [
        {
            "name": "Summer Special Flash Sale",
            "start": "2024-05-18",
            "end": "2024-05-22",
            "type": "Flash Sale",
            "festival": "summer_sale",
            "base_disc": 15.0,
        },
        {
            "name": "Monsoon Mega Savings",
            "start": "2024-07-12",
            "end": "2024-07-16",
            "type": "Flash Sale",
            "festival": "monsoon_sale",
            "base_disc": 18.0,
        },
    ]
    
    windows = [
        {**sale, **{key: str(year) + sale[key][4:] for key in ("start", "end")}}
        for year in range(int(config.start_date[:4]), int(config.end_date[:4]) + 1)
        for sale in seasonal_specials
    ]
    for s in windows:
        if s["start"] >= config.start_date and s["end"] <= config.end_date:
            disc = float(s["base_disc"] + rng.uniform(-2.0, 4.0))
            disc = round(min(config.max_discount_pct, max(5.0, disc)), 1)
            records.append({
                "promotion_id": f"PROM{promo_counter:03d}",
                "promotion_name": s["name"],
                "start_date": s["start"],
                "end_date": s["end"],
                "discount_pct": disc,
                "promotion_type": s["type"],
                "festival": s["festival"],
            })
            promo_counter += 1
            
    df = pd.DataFrame(records)
    return df
