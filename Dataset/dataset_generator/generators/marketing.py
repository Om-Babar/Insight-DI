"""Marketing generator module for InsightDI.

Simulates daily marketing spend across channels and non-linear marketing funnel:
Spend -> Impressions (CPM) -> Clicks (CTR) -> Conversions (CR).
Does NOT equate conversions directly to orders; provides marketing signal for demand engine.
"""

from typing import List, Dict, Any
import datetime
import numpy as np
import pandas as pd

from dataset_generator.config.parameters import DatasetConfig

# Typical baseline synthetic channel funnel metrics
CHANNEL_FUNNEL_CONFIG = {
    "Search": {"cpm_range": (180.0, 320.0), "ctr_range": (0.025, 0.045), "cr_range": (0.025, 0.040)},
    "Social Media": {"cpm_range": (120.0, 240.0), "ctr_range": (0.015, 0.030), "cr_range": (0.018, 0.032)},
    "Email": {"cpm_range": (40.0, 90.0), "ctr_range": (0.035, 0.065), "cr_range": (0.030, 0.055)},
    "Display": {"cpm_range": (80.0, 160.0), "ctr_range": (0.008, 0.018), "cr_range": (0.010, 0.022)},
    "Affiliate": {"cpm_range": (140.0, 260.0), "ctr_range": (0.020, 0.035), "cr_range": (0.022, 0.038)},
}


def generate_marketing(
    config: DatasetConfig,
    promotions_df: pd.DataFrame,
    rng: np.random.Generator
) -> pd.DataFrame:
    """Generate daily marketing activity and funnel metrics across channels.
    
    Args:
        config: DatasetConfig instance.
        promotions_df: Generated promotions DataFrame.
        rng: Deterministic numpy random generator.
        
    Returns:
        pd.DataFrame containing marketing table.
    """
    start_dt = datetime.date.fromisoformat(config.start_date)
    end_dt = datetime.date.fromisoformat(config.end_date)
    total_days = (end_dt - start_dt).days + 1
    
    records = []
    marketing_counter = 1
    
    for d in range(total_days):
        cur_date = start_dt + datetime.timedelta(days=d)
        cur_date_str = cur_date.isoformat()
        
        # Check active promotional events on this date
        active_promos = [
            promo for _, promo in promotions_df.iterrows()
            if promo["start_date"] <= cur_date_str <= promo["end_date"]
        ]
        is_promo = len(active_promos) > 0
        promo_boost = 1.45 if is_promo else 1.0
        
        # Weekend lift (Saturday/Sunday)
        is_weekend = cur_date.weekday() >= 5
        weekend_boost = 1.15 if is_weekend else 1.0
        
        for channel in config.marketing_channels:
            base_spend_min, base_spend_max = config.marketing_daily_spend_range.get(
                channel, (300.0, 1500.0)
            )
            raw_spend = rng.uniform(base_spend_min, base_spend_max) * promo_boost * weekend_boost
            # Stochastic noise
            spend = round(float(raw_spend * rng.uniform(0.90, 1.10)), 2)
            
            f_cfg = CHANNEL_FUNNEL_CONFIG.get(
                channel,
                {"cpm_range": (100.0, 200.0), "ctr_range": (0.02, 0.03), "cr_range": (0.02, 0.03)}
            )
            
            # Non-linear CPM with slight saturation
            cpm = rng.uniform(f_cfg["cpm_range"][0], f_cfg["cpm_range"][1])
            # impressions = (spend / cpm) * 1000 with noise
            impressions = int(max(50, (spend / cpm) * 1000 * rng.uniform(0.92, 1.08)))
            
            # CTR
            ctr = rng.uniform(f_cfg["ctr_range"][0], f_cfg["ctr_range"][1])
            clicks = int(max(1, impressions * ctr * rng.uniform(0.90, 1.10)))
            
            # CR (Conversion Rate lifts during promotional events)
            cr_boost = 1.25 if is_promo else 1.0
            cr = rng.uniform(f_cfg["cr_range"][0], f_cfg["cr_range"][1]) * cr_boost
            conversions = int(max(0, clicks * cr * rng.uniform(0.85, 1.15)))
            
            records.append({
                "marketing_id": f"MKT{marketing_counter:06d}",
                "date": cur_date_str,
                "channel": channel,
                "spend": spend,
                "impressions": impressions,
                "clicks": clicks,
                "conversions": conversions,
            })
            marketing_counter += 1
            
    df = pd.DataFrame(records)
    return df
