"""Bias, Diversity & Representation Audit for InsightDI.

Evaluates categorical distributions and outcome metrics across:
- State & City (geographic skew)
- Age group
- Gender
- Customer segment
- Loyalty status
- Product category
- Sales channel
- Payment method

Flags potential generator-induced assumptions and provides transparent disclosure.
Explicitly avoids claiming the dataset is 'bias-free' or perfectly representative of India.
"""

from typing import Dict, Any, List
from pathlib import Path
import json
import pandas as pd
import numpy as np


def compute_distribution_profile(series: pd.Series) -> Dict[str, Any]:
    """Calculate frequency counts, percentages, and normalized entropy for a categorical variable."""
    counts = series.value_counts()
    total = len(series)
    pcts = (counts / total * 100.0).round(2).to_dict()
    
    # Normalized Shannon entropy as a measure of diversity (0 = completely concentrated, 1 = perfectly uniform)
    probs = counts / total
    k = len(counts)
    if k > 1:
        entropy = -float(np.sum(probs * np.log(probs + 1e-12)))
        max_entropy = float(np.log(k))
        diversity_index = round(entropy / max_entropy, 4)
    else:
        diversity_index = 0.0
        
    return {
        "unique_categories": k,
        "percentages": pcts,
        "diversity_index": diversity_index,
    }


def audit_dataset_bias(datasets: Dict[str, pd.DataFrame], output_dir: Path = None) -> Dict[str, Any]:
    """Run comprehensive representation and outcome distribution audit.
    
    Args:
        datasets: Dictionary of dataset tables.
        output_dir: Optional output directory to persist bias_audit.json.
        
    Returns:
        Dict containing full bias audit report.
    """
    customers_df = datasets["customers"]
    orders_df = datasets["orders"]
    order_items_df = datasets["order_items"]
    products_df = datasets["products"]
    
    # Merge orders with customers for demographic cross-tabulation
    cust_orders = orders_df.merge(customers_df, on="customer_id", how="left")
    
    # Merge order items with products for category outcome cross-tabulation
    items_prods = order_items_df.merge(products_df[["product_id", "category"]], on="product_id", how="left")
    
    audit_report = {
        "audit_title": "InsightDI Synthetic Dataset Representation & Bias Audit",
        "dataset_scope": "Indian E-Commerce SME Simulation (Synthetic)",
        "disclaimer": (
            "This dataset is synthetically generated using parameterized assumptions. "
            "It is NOT claimed to be 'bias-free', nor does it pretend to be an exact census-grade replica "
            "of the entire Indian population or macroeconomic retail sector. "
            "Distributions reflect an urban and semi-urban e-commerce customer base."
        ),
        "demographic_representation": {},
        "outcome_disparities": {},
        "generator_assumptions_and_warnings": [],
    }
    
    # 1. Geographic Representation
    state_prof = compute_distribution_profile(customers_df["state"])
    city_prof = compute_distribution_profile(customers_df["city"])
    audit_report["demographic_representation"]["state"] = state_prof
    audit_report["demographic_representation"]["city"] = city_prof
    
    # 2. Age Group & Gender Representation
    age_prof = compute_distribution_profile(customers_df["age_group"])
    gender_prof = compute_distribution_profile(customers_df["gender"])
    audit_report["demographic_representation"]["age_group"] = age_prof
    audit_report["demographic_representation"]["gender"] = gender_prof
    
    # 3. Customer Segment & Loyalty
    seg_prof = compute_distribution_profile(customers_df["customer_segment"])
    loyalty_prof = compute_distribution_profile(customers_df["loyalty_status"])
    audit_report["demographic_representation"]["customer_segment"] = seg_prof
    audit_report["demographic_representation"]["loyalty_status"] = loyalty_prof
    
    # 4. Product Category Representation
    cat_prof = compute_distribution_profile(products_df["category"])
    audit_report["demographic_representation"]["product_category"] = cat_prof
    
    # 5. Channel & Payment Method
    channel_prof = compute_distribution_profile(orders_df["channel"])
    payment_prof = compute_distribution_profile(orders_df["payment_method"])
    audit_report["demographic_representation"]["sales_channel"] = channel_prof
    audit_report["demographic_representation"]["payment_method"] = payment_prof
    
    # 6. Outcome Disparities: Average Spend by Demographics
    audit_report["outcome_disparities"]["avg_spend_by_customer_segment"] = (
        cust_orders.groupby("customer_segment")["total_amount"].mean().round(2).to_dict()
    )
    audit_report["outcome_disparities"]["avg_spend_by_gender"] = (
        cust_orders.groupby("gender")["total_amount"].mean().round(2).to_dict()
    )
    audit_report["outcome_disparities"]["avg_spend_by_age_group"] = (
        cust_orders.groupby("age_group")["total_amount"].mean().round(2).to_dict()
    )
    audit_report["outcome_disparities"]["return_rate_by_channel"] = (
        (orders_df["order_status"] == "Returned").groupby(orders_df["channel"]).mean().round(4).to_dict()
    )
    audit_report["outcome_disparities"]["revenue_by_product_category"] = (
        items_prods.groupby("category")["final_price"].sum().round(2).to_dict()
    )
    
    # 7. Identify Warnings and Generator-Induced Assumptions
    warnings = []
    
    # Check geographic concentration
    top_state_share = max(state_prof["percentages"].values())
    if top_state_share > 25.0:
        warnings.append({
            "dimension": "Geographic State",
            "warning": f"State concentration: largest state accounts for {top_state_share}% of customer base.",
            "impact": "Regional demand patterns will be influenced by top metro state."
        })
        
    # Check age skew
    young_share = age_prof["percentages"].get("18-24", 0) + age_prof["percentages"].get("25-34", 0)
    if young_share > 60.0:
        warnings.append({
            "dimension": "Age Demographics",
            "warning": f"Digital skew: Ages 18-34 represent {young_share}% of simulated customers.",
            "impact": "Reflects digital-native e-commerce shoppers rather than national age distribution."
        })
        
    # Check UPI prominence
    upi_share = payment_prof["percentages"].get("UPI", 0)
    if upi_share > 50.0:
        warnings.append({
            "dimension": "Payment Instrument",
            "warning": f"UPI dominance: UPI comprises {upi_share}% of total transactions.",
            "impact": "Assumes high digital payment penetration typical of Indian SME commerce."
        })
        
    # Check customer segment spending ratio
    high_val = audit_report["outcome_disparities"]["avg_spend_by_customer_segment"].get("High Value", 0)
    budget = audit_report["outcome_disparities"]["avg_spend_by_customer_segment"].get("Budget / Price Sensitive", 1)
    ratio = round(high_val / budget, 2)
    warnings.append({
        "dimension": "Customer Purchasing Power",
        "warning": f"High Value customers outspend Budget customers by {ratio}x per order.",
        "impact": "Intentionally designed to enable downstream segmentation and CLV modeling."
    })
    
    audit_report["generator_assumptions_and_warnings"] = warnings
    
    if output_dir:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        with open(output_dir / "bias_audit.json", "w") as f:
            json.dump(audit_report, f, indent=2)
            
    return audit_report
