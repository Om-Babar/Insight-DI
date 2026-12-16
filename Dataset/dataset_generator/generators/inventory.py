"""Inventory generator module for InsightDI.

Simulates daily inventory movement reconciling with actual order demand:
closing_stock = opening_stock + restocked_units - units_sold.
Guarantees non-negative inventory balances, reorder replenishment, and stockout tracking.
"""

from typing import Tuple, Dict, Any, List
import datetime
import numpy as np
import pandas as pd

from dataset_generator.config.parameters import DatasetConfig


def generate_inventory(
    config: DatasetConfig,
    products_df: pd.DataFrame,
    orders_df: pd.DataFrame,
    order_items_df: pd.DataFrame,
    rng: np.random.Generator
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Generate daily inventory movements reconciled with order items sales.
    
    Args:
        config: DatasetConfig instance.
        products_df: Generated products table.
        orders_df: Generated orders table.
        order_items_df: Generated order items table.
        rng: Deterministic numpy random generator.
        
    Returns:
        Tuple of (inventory_df, updated_products_df).
    """
    start_dt = datetime.date.fromisoformat(config.start_date)
    end_dt = datetime.date.fromisoformat(config.end_date)
    total_days = (end_dt - start_dt).days + 1
    
    # 1. Join order_items with orders to get (order_date, product_id, quantity)
    merged_items = order_items_df.merge(orders_df[["order_id", "order_date"]], on="order_id", how="left")
    # Daily units sold per (product_id, order_date)
    daily_sales = merged_items.groupby(["product_id", "order_date"])["quantity"].sum().to_dict()
    
    inventory_records = []
    inv_counter = 1
    
    # Track current stock per product across simulation days
    # Initial opening stock from products table
    stock_tracker = {}
    reorder_tracker = {}
    for _, prod in products_df.iterrows():
        p_id = prod["product_id"]
        stock_tracker[p_id] = int(prod["current_stock"])
        reorder_tracker[p_id] = int(prod["reorder_level"])
        
    prod_ids = list(products_df["product_id"])
    all_dates = [start_dt + datetime.timedelta(days=d) for d in range(total_days)]
    
    for cur_date in all_dates:
        cur_date_str = cur_date.isoformat()
        
        for p_id in prod_ids:
            opening = stock_tracker[p_id]
            reorder_lvl = reorder_tracker[p_id]
            sold = daily_sales.get((p_id, cur_date_str), 0)
            
            # If demand exceeds opening stock, fulfilled units sold cannot exceed available stock
            # (In physical reality, an SME cannot deliver more units than available on that day)
            actual_sold = min(opening, sold)
            
            # Determine restocking
            # Restock triggered if stock drops to or below reorder level
            remaining = opening - actual_sold
            restocked = 0
            if remaining <= reorder_lvl:
                # Restock batch sized to bring stock comfortably above reorder level
                restock_batch = int(reorder_lvl * rng.uniform(2.5, 4.5))
                # 85% chance restock arrives today, 15% delayed supplier stockout
                if rng.random() < 0.85:
                    restocked = restock_batch
                else:
                    restocked = 0
                    
            closing = remaining + restocked
            stockout_flag = 1 if closing == 0 else 0
            
            inventory_records.append({
                "inventory_id": f"INV{inv_counter:08d}",
                "product_id": p_id,
                "date": cur_date_str,
                "opening_stock": opening,
                "units_sold": actual_sold,
                "restocked_units": restocked,
                "closing_stock": closing,
                "stockout_flag": stockout_flag,
            })
            inv_counter += 1
            
            # Next day's opening stock is today's closing stock
            stock_tracker[p_id] = closing
            
    inventory_df = pd.DataFrame(inventory_records)
    
    # Update products_df current_stock to reflect final day closing stock
    updated_products_df = products_df.copy()
    updated_products_df["current_stock"] = updated_products_df["product_id"].map(stock_tracker)
    
    return inventory_df, updated_products_df
