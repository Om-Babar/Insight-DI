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


class ReturnLedger:
    """Book only issued units, at the end of their actual return date."""
    def __init__(self):
        self.pending = {}

    def schedule(self, day, product, units, status, return_date):
        if status != "Returned" or not units:
            return
        if pd.isna(return_date):
            raise ValueError("Returned order requires a return date")
        due = pd.Timestamp(return_date).date().isoformat()
        if due < day:
            raise ValueError("Return precedes order")
        bucket = self.pending.setdefault(due, {})
        bucket[product] = bucket.get(product, 0) + units

    def receive(self, day):
        return self.pending.pop(day, {})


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
    
    orders = orders_df.set_index("order_id", verify_integrity=True)
    lines = order_items_df.join(orders[["order_date", "order_status", "return_date"]], on="order_id")
    if lines.order_status.isna().any():
        raise ValueError("Missing order or order status")
    lines = lines[lines.order_status != "Cancelled"].copy()
    lines["order_date"] = pd.to_datetime(lines.order_date).dt.strftime("%Y-%m-%d")
    demand = {}
    for day, pid, qty, status, due in lines[
        ["order_date", "product_id", "quantity", "order_status", "return_date"]
    ].itertuples(index=False, name=None):
        demand.setdefault(day, []).append((pid, qty, status, due))
    returns = ReturnLedger()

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
        
        # Allocate in line order. An unfilled unit cannot come back later.
        issued = {}
        for pid, qty, status, due in demand.get(cur_date_str, []):
            used = issued.get(pid, 0)
            filled = min(qty, stock_tracker[pid] - used)
            issued[pid] = used + filled
            returns.schedule(cur_date_str, pid, filled, status, due)
        received = returns.receive(cur_date_str)
        for p_id in prod_ids:
            opening = stock_tracker[p_id]
            reorder_lvl = reorder_tracker[p_id]
            actual_sold = issued.get(p_id, 0)
            remaining = opening - actual_sold
            restocked = received.get(p_id, 0)
            if remaining + restocked <= reorder_lvl:
                # Restock batch sized to bring stock comfortably above reorder level
                restock_batch = int(reorder_lvl * rng.uniform(2.5, 4.5))
                # 85% chance restock arrives today, 15% delayed supplier stockout
                if rng.random() < 0.85:
                    restocked += restock_batch
                    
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
