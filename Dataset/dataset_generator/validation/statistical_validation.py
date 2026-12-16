"""Statistical, Relational & Seasonality Validation (Advisory Evaluation).

Computes distribution metrics, correlation sanity, and seasonality lift ratios.
Reports metrics and advisory threshold checks without simplistic hard-failure gating.
"""

from typing import Dict, Any
import numpy as np
import pandas as pd
from scipy import stats

from dataset_generator.config.parameters import DatasetConfig


def evaluate_statistical_fidelity(
    datasets: Dict[str, pd.DataFrame],
    config: DatasetConfig
) -> Dict[str, Any]:
    """Calculate statistical, relational, and business relationship metrics.
    
    Returns:
        Dict containing statistical summary, distributions, and advisory evaluations.
    """
    orders_df = datasets["orders"]
    order_items_df = datasets["order_items"]
    promotions_df = datasets["promotions"]
    marketing_df = datasets["marketing"]
    products_df = datasets["products"]
    customers_df = datasets["customers"]
    
    report = {
        "level": "Statistical, Relational & Seasonality Evaluation",
        "is_hard_gate": False,
        "metrics": {},
        "advisory_checks": {},
    }
    
    # 1. Seasonality Lift Ratio (Festival vs Normal Days)
    fest_start_dates = promotions_df["start_date"].tolist()
    fest_end_dates = promotions_df["end_date"].tolist()
    
    def is_festival_date(d_str: str) -> bool:
        for s, e in zip(fest_start_dates, fest_end_dates):
            if s <= d_str <= e:
                return True
        return False
        
    orders_copy = orders_df.copy()
    orders_copy["is_festival"] = orders_copy["order_date"].apply(is_festival_date)
    
    daily_orders = orders_copy.groupby(["order_date", "is_festival"])["total_amount"].agg(["count", "sum"]).reset_index()
    fest_daily_rev = daily_orders[daily_orders["is_festival"] == True]["sum"].mean()
    norm_daily_rev = daily_orders[daily_orders["is_festival"] == False]["sum"].mean()
    
    lift_ratio = float(fest_daily_rev / max(1.0, norm_daily_rev)) if norm_daily_rev and not np.isnan(norm_daily_rev) else 1.0
    report["metrics"]["seasonality_festival_lift_ratio"] = round(lift_ratio, 3)
    report["advisory_checks"]["seasonality_lift_achieved"] = {
        "value": round(lift_ratio, 3),
        "threshold": config.min_festival_lift_ratio,
        "advisory_pass": bool(lift_ratio >= config.min_festival_lift_ratio),
    }
    
    # 2. Marketing Funnel Correlations
    # Spend vs Impressions and Spend vs Clicks
    spend_imp_corr = float(marketing_df["spend"].corr(marketing_df["impressions"]))
    spend_click_corr = float(marketing_df["spend"].corr(marketing_df["clicks"]))
    report["metrics"]["marketing_spend_impression_correlation"] = round(spend_imp_corr, 3)
    report["metrics"]["marketing_spend_clicks_correlation"] = round(spend_click_corr, 3)
    report["advisory_checks"]["marketing_funnel_monotonicity"] = {
        "spend_impressions_corr": round(spend_imp_corr, 3),
        "advisory_pass": bool(spend_imp_corr > 0.70),
    }
    
    # 3. Price & Order Amount Moments
    tot = orders_df["total_amount"]
    report["metrics"]["order_total_stats"] = {
        "mean": round(float(tot.mean()), 2),
        "median": round(float(tot.median()), 2),
        "std": round(float(tot.std()), 2),
        "min": round(float(tot.min()), 2),
        "max": round(float(tot.max()), 2),
        "q25": round(float(tot.quantile(0.25)), 2),
        "q75": round(float(tot.quantile(0.75)), 2),
    }
    
    # 4. Customer Segment Spending Differences
    cust_spend = orders_df.groupby("customer_id")["total_amount"].sum().reset_index()
    cust_merged = cust_spend.merge(customers_df[["customer_id", "customer_segment"]], on="customer_id")
    segment_avg_spend = cust_merged.groupby("customer_segment")["total_amount"].mean().round(2).to_dict()
    report["metrics"]["average_spend_by_customer_segment"] = segment_avg_spend
    
    # Check if High Value segment outspends Budget segment
    high_val_spend = segment_avg_spend.get("High Value", 0)
    budget_spend = segment_avg_spend.get("Budget / Price Sensitive", 0)
    report["advisory_checks"]["segment_spending_separation"] = {
        "high_value_avg": high_val_spend,
        "budget_avg": budget_spend,
        "advisory_pass": bool(high_val_spend > budget_spend),
    }
    
    # 5. Product Rating Normality / Distribution Sanity (Shapiro-Wilk / KS test)
    ratings = products_df["rating"]
    ks_stat, ks_p = stats.kstest(ratings, 'norm', args=(ratings.mean(), ratings.std()))
    report["metrics"]["rating_distribution_ks_test"] = {
        "statistic": round(float(ks_stat), 4),
        "p_value": round(float(ks_p), 4),
    }
    
    return report
