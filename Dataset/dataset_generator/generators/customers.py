"""Customer generator module for InsightDI.

Generates synthetic Indian e-commerce SME customers without any PII.
Demographics, segments, loyalty status, and payment preferences are configurable.
"""

from typing import Dict, Any, List
import datetime
import numpy as np
import pandas as pd

from dataset_generator.config.parameters import DatasetConfig
from dataset_generator.config.geographic_data import INDIAN_LOCATIONS, TIER_DISTRIBUTION


def generate_customers(config: DatasetConfig, rng: np.random.Generator) -> pd.DataFrame:
    """Generate synthetic customer profiles.
    
    Args:
        config: DatasetConfig instance.
        rng: Deterministic numpy random generator.
        
    Returns:
        pd.DataFrame containing customers table.
    """
    n = config.num_customers
    
    # 1. Customer IDs
    customer_ids = [f"CUST{i+1:05d}" for i in range(n)]
    
    # 2. Age groups & gender
    age_keys = list(config.age_groups.keys())
    age_probs = list(config.age_groups.values())
    age_groups = rng.choice(age_keys, size=n, p=age_probs)
    
    gender_keys = list(config.gender_distribution.keys())
    gender_probs = list(config.gender_distribution.values())
    genders = rng.choice(gender_keys, size=n, p=gender_probs)
    
    # 3. Geographic locations (Tier-weighted selection of Indian cities)
    location_weights = []
    for loc in INDIAN_LOCATIONS:
        weight = TIER_DISTRIBUTION.get(loc["tier"], 0.33)
        location_weights.append(weight)
    location_probs = np.array(location_weights) / sum(location_weights)
    loc_indices = rng.choice(len(INDIAN_LOCATIONS), size=n, p=location_probs)
    cities = [INDIAN_LOCATIONS[i]["city"] for i in loc_indices]
    states = [INDIAN_LOCATIONS[i]["state"] for i in loc_indices]
    
    # 4. Customer Segments
    seg_keys = list(config.customer_segments.keys())
    seg_probs = list(config.customer_segments.values())
    segments = rng.choice(seg_keys, size=n, p=seg_probs)
    
    # 5. Loyalty Status (Probabilistically conditioned on segment)
    loyalty_keys = list(config.loyalty_status_distribution.keys())
    loyalty_statuses = []
    for seg in segments:
        if seg == "High Value":
            p = [0.10, 0.30, 0.40, 0.20]  # Higher chance of Gold/Platinum
        elif seg == "Loyal":
            p = [0.20, 0.45, 0.30, 0.05]
        elif seg == "Regular":
            p = [0.65, 0.25, 0.09, 0.01]
        else:  # Budget / Occasional
            p = [0.85, 0.13, 0.02, 0.00]
        loyalty_statuses.append(rng.choice(loyalty_keys, p=p))
        
    # 6. Preferred Payment Method (Probabilistically conditioned on tier / segment)
    pay_keys = list(config.payment_methods.keys())
    payment_methods = []
    for i in range(n):
        tier = INDIAN_LOCATIONS[loc_indices[i]]["tier"]
        if tier == "Tier-3":
            # Higher COD in Tier-3
            p = [0.45, 0.10, 0.35, 0.05, 0.05]
        elif tier == "Tier-2":
            p = [0.55, 0.18, 0.18, 0.05, 0.04]
        else:
            # Tier-1 UPI & Card heavy
            p = [0.62, 0.26, 0.05, 0.04, 0.03]
        payment_methods.append(rng.choice(pay_keys, p=p))
        
    # 7. Registration Date (prior to or during early period)
    start_dt = datetime.date.fromisoformat(config.start_date)
    # Customers registered anywhere between 365 days prior to start_date and early within year
    # Ensuring early registration pool exists so customers can immediately purchase
    registration_dates = []
    pre_start = start_dt - datetime.timedelta(days=365)
    total_span_days = 365 + 180  # Up to middle of dataset year
    for _ in range(n):
        offset = int(rng.integers(0, total_span_days))
        reg_dt = pre_start + datetime.timedelta(days=offset)
        registration_dates.append(reg_dt.isoformat())
        
    df = pd.DataFrame({
        "customer_id": customer_ids,
        "age_group": age_groups,
        "gender": genders,
        "city": cities,
        "state": states,
        "customer_segment": segments,
        "loyalty_status": loyalty_statuses,
        "preferred_payment_method": payment_methods,
        "registration_date": registration_dates,
    })
    
    return df
