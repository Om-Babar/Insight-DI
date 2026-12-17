"""Order and Order-Item generator module for InsightDI.

Driven by the central DemandEngine.
Generates orders and order items maintaining:
- Customer registration date <= order date
- Reconciled order item pricing: final_price = unit_price * (1 - discount_pct / 100)
- Reconciled order total: total_amount = sum(final_price * quantity)
- Promotion date validity
"""

from typing import Tuple, List, Dict, Any
import datetime
import numpy as np
import pandas as pd

from dataset_generator.config.parameters import DatasetConfig
from dataset_generator.generators.demand_engine import DemandEngine


def generate_orders_and_items(
    config: DatasetConfig,
    customers_df: pd.DataFrame,
    products_df: pd.DataFrame,
    promotions_df: pd.DataFrame,
    competitors_df: pd.DataFrame,
    marketing_df: pd.DataFrame,
    rng: np.random.Generator,
    *, engine_cls=DemandEngine
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Generate orders and order items tables relationally linked to catalog and demand.
    
    Args:
        config: DatasetConfig instance.
        customers_df: Generated customers.
        products_df: Generated products.
        promotions_df: Generated promotions.
        competitors_df: Generated competitors.
        marketing_df: Generated marketing.
        rng: Deterministic numpy random generator.
        
    Returns:
        Tuple of (orders_df, order_items_df).
    """
    engine = engine_cls(
        config=config,
        products_df=products_df,
        promotions_df=promotions_df,
        competitors_df=competitors_df,
        marketing_df=marketing_df,
        rng=rng
    )
    
    start_dt = datetime.date.fromisoformat(config.start_date)
    end_dt = datetime.date.fromisoformat(config.end_date)
    total_days = (end_dt - start_dt).days + 1
    
    # 1. Calculate daily order arrival capacity across the year
    # Target total orders = config.num_orders
    daily_weights = []
    all_dates = []
    for d in range(total_days):
        cur_date = start_dt + datetime.timedelta(days=d)
        all_dates.append(cur_date)
        season_mult = engine.get_date_seasonality_factor(cur_date)
        mkt_lift = engine.get_marketing_lift(cur_date.isoformat())
        _, promo_disc = engine.get_active_promotion(cur_date.isoformat())
        promo_mult = 1.0 + (promo_disc / 100.0) * 1.2 if promo_disc > 0 else 1.0
        # Daily arrival weight
        dw = season_mult * mkt_lift * promo_mult * float(np.exp(rng.normal(0, 0.10)))
        daily_weights.append(dw)
        
    daily_probs = np.array(daily_weights) / sum(daily_weights)
    
    # Allocate total orders per day using multinomial distribution
    daily_order_counts = rng.multinomial(config.num_orders, daily_probs)
    
    # Fast lookups
    prod_id_list = products_df["product_id"].values
    prod_dict = products_df.set_index("product_id").to_dict(orient="index")
    
    # Customer registration lookup
    cust_reg_series = pd.to_datetime(customers_df["registration_date"])
    
    channel_keys = list(config.sales_channels.keys())
    channel_probs = list(config.sales_channels.values())
    
    status_keys = list(config.order_status_distribution.keys())
    status_probs = list(config.order_status_distribution.values())
    
    orders_records = []
    items_records = []
    order_counter = 1
    item_counter = 1
    
    for day_idx, cur_date in enumerate(all_dates):
        cur_date_str = cur_date.isoformat()
        num_day_orders = daily_order_counts[day_idx]
        if num_day_orders == 0:
            continue
            
        # Active promotion on this day
        active_promo_id, active_promo_discount = engine.get_active_promotion(cur_date_str)
        is_fest = cur_date_str in engine.festival_by_date
        
        # Valid customers registered on or before today
        eligible_mask = (cust_reg_series.dt.date <= cur_date)
        eligible_customers = customers_df[eligible_mask]
        if eligible_customers.empty:
            # Fallback to earliest registered customer
            eligible_customers = customers_df.iloc[[0]]
            
        # Compute purchase propensities for eligible customers
        cust_weights = [
            engine.get_customer_purchase_propensity(segment, active_promo_discount, is_fest)
            for segment in eligible_customers["customer_segment"]
        ]
        cust_probs = np.array(cust_weights) / sum(cust_weights)
        
        # Select purchasing customers for today's orders
        selected_cust_indices = rng.choice(len(eligible_customers), size=num_day_orders, p=cust_probs, replace=True)
        selected_customers = eligible_customers.iloc[selected_cust_indices]
        
        # Compute today's product demand distribution
        prod_weights = engine.compute_daily_product_demand_weights(cur_date, active_promo_discount)
        
        cust_records = selected_customers[["customer_id", "preferred_payment_method", "customer_segment"]].to_dict(orient="records")
        for cust in cust_records:
            order_id = f"ORD{order_counter:07d}"
            order_counter += 1
            
            # Channel selection
            channel = rng.choice(channel_keys, p=channel_probs)
            
            # Payment method: 80% preferred, 20% alternative
            pref_pay = cust["preferred_payment_method"]
            if rng.random() < 0.80:
                pay_method = pref_pay
            else:
                other_keys = [k for k in config.payment_methods.keys() if k != pref_pay]
                pay_method = rng.choice(other_keys)
                
            # Promotion attribution: 85% probability of applying active promotion
            if active_promo_id and rng.random() < 0.85:
                applied_promo_id = active_promo_id
                applied_discount_pct = active_promo_discount
            else:
                applied_promo_id = None
                applied_discount_pct = 0.0
                
            order_status = rng.choice(status_keys, p=status_probs)
            
            # Basket size: 1 to 3 items per order (High Value / Loyal customers have slightly larger baskets)
            if cust["customer_segment"] in ("High Value", "Loyal"):
                num_items = int(rng.choice([1, 2, 3, 4], p=[0.40, 0.35, 0.18, 0.07]))
            else:
                num_items = int(rng.choice([1, 2, 3], p=[0.70, 0.23, 0.07]))
                
            # Sample unique products for this order
            chosen_prod_ids = rng.choice(prod_id_list, size=num_items, p=prod_weights, replace=False)
            
            order_item_totals = []
            for p_id in chosen_prod_ids:
                p_data = prod_dict[p_id]
                unit_price = float(p_data["selling_price"])
                cost_price = float(p_data["cost_price"])
                
                # Quantity: mostly 1, occasionally 2 or 3
                quantity = int(rng.choice([1, 2, 3], p=[0.82, 0.14, 0.04]))
                
                # Item discount: applied promo discount plus slight stochastic variation if no promo
                if applied_discount_pct > 0:
                    item_disc = applied_discount_pct
                else:
                    # Occasional clearance or loyalty discount (10% chance)
                    item_disc = round(float(rng.uniform(5.0, 15.0)), 1) if rng.random() < 0.10 else 0.0
                    
                # Strict pricing formula
                # final_price = unit_price * (1 - discount_pct / 100)
                final_price = round(unit_price * (1.0 - item_disc / 100.0), 2)
                item_total = round(final_price * quantity, 2)
                order_item_totals.append(item_total)
                
                items_records.append({
                    "order_item_id": f"ITEM{item_counter:08d}",
                    "order_id": order_id,
                    "product_id": p_id,
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "cost_price": cost_price,
                    "discount_pct": item_disc,
                    "final_price": final_price,
                })
                item_counter += 1
                
            order_total_amount = round(sum(order_item_totals), 2)

            # Return & Refund Logic
            if order_status == "Returned":
                refund_amount = round(order_total_amount * config.refund_rate, 2)
                return_offset = int(rng.integers(config.return_window_days_min, config.return_window_days_max + 1))
                return_date = (cur_date + datetime.timedelta(days=return_offset)).isoformat()
            else:
                refund_amount = 0.0
                return_date = None
            
            orders_records.append({
                "order_id": order_id,
                "customer_id": cust["customer_id"],
                "order_date": cur_date_str,
                "order_status": order_status,
                "channel": channel,
                "payment_method": pay_method,
                "promotion_id": applied_promo_id,
                "total_amount": order_total_amount,
                "refund_amount": refund_amount,
                "return_date": return_date,
            })
            
    orders_df = pd.DataFrame(orders_records)
    order_items_df = pd.DataFrame(items_records)
    return orders_df, order_items_df
