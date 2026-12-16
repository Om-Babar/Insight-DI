"""Level 3 Validation: Business Rules and Consistency Invariants (Hard Gate)."""

from typing import Dict, Any, List
import pandas as pd
import numpy as np


def validate_business_rules(datasets: Dict[str, pd.DataFrame], max_discount_pct: float = 70.0) -> Dict[str, Any]:
    """Validate all domain business rules and accounting reconciliations.
    
    Returns:
        Dict with status (PASS/FAIL), check details, and violation counts.
    """
    results = {
        "status": "PASS",
        "level": "Level 3: Business Rules & Accounting Invariants",
        "is_hard_gate": True,
        "rule_reports": {},
        "failures": [],
    }
    
    customers_df = datasets["customers"]
    products_df = datasets["products"]
    orders_df = datasets["orders"]
    order_items_df = datasets["order_items"]
    inventory_df = datasets["inventory"]
    promotions_df = datasets["promotions"]
    
    # BR-01: Customer Registration Precedes First Order
    cust_orders = orders_df.groupby("customer_id")["order_date"].min().reset_index()
    cust_merged = cust_orders.merge(customers_df[["customer_id", "registration_date"]], on="customer_id")
    reg_violations = int((cust_merged["registration_date"] > cust_merged["order_date"]).sum())
    results["rule_reports"]["BR-01-CUSTOMER-TEMPORAL"] = {
        "description": "customer.registration_date <= first order_date",
        "violations": reg_violations,
        "status": "PASS" if reg_violations == 0 else "FAIL"
    }
    if reg_violations > 0:
        results["status"] = "FAIL"
        results["failures"].append(f"BR-01: {reg_violations} customers have order dates earlier than registration date.")
        
    # BR-03: Order Item Final Price Reconciliation
    # final_price = unit_price * (1 - discount_pct / 100)
    expected_final = np.round(order_items_df["unit_price"] * (1.0 - order_items_df["discount_pct"] / 100.0), 2)
    diff = np.abs(order_items_df["final_price"] - expected_final)
    price_violations = int((diff > 0.02).sum())
    results["rule_reports"]["BR-03-PRICE-CONSISTENCY"] = {
        "description": "final_price == round(unit_price * (1 - discount_pct / 100), 2)",
        "violations": price_violations,
        "status": "PASS" if price_violations == 0 else "FAIL"
    }
    if price_violations > 0:
        results["status"] = "FAIL"
        results["failures"].append(f"BR-03: {price_violations} order items have discordant final_price.")
        
    # BR-04: Order Total Amount Reconciliation
    # total_amount == sum(final_price * quantity)
    item_totals = order_items_df.copy()
    item_totals["calc_total"] = np.round(item_totals["final_price"] * item_totals["quantity"], 2)
    sum_per_order = item_totals.groupby("order_id")["calc_total"].sum().reset_index()
    order_merge = orders_df.merge(sum_per_order, on="order_id", how="left")
    tot_diff = np.abs(order_merge["total_amount"] - order_merge["calc_total"])
    total_violations = int((tot_diff > 0.05).sum())
    results["rule_reports"]["BR-04-ORDER-TOTAL-RECONCILIATION"] = {
        "description": "order.total_amount == sum(final_price * quantity)",
        "violations": total_violations,
        "status": "PASS" if total_violations == 0 else "FAIL"
    }
    if total_violations > 0:
        results["status"] = "FAIL"
        results["failures"].append(f"BR-04: {total_violations} orders have mismatched total_amount.")
        
    # BR-05 & BR-06: Inventory Reconciliation & Non-Negativity
    # closing_stock = opening_stock + restocked_units - units_sold
    expected_closing = inventory_df["opening_stock"] + inventory_df["restocked_units"] - inventory_df["units_sold"]
    inv_reconcile_viol = int((inventory_df["closing_stock"] != expected_closing).sum())
    neg_stock_viol = int((inventory_df["closing_stock"] < 0).sum() + (inventory_df["opening_stock"] < 0).sum())
    results["rule_reports"]["BR-05-INVENTORY-CONSERVATION"] = {
        "description": "closing_stock == opening_stock + restocked_units - units_sold",
        "violations": inv_reconcile_viol,
        "status": "PASS" if inv_reconcile_viol == 0 else "FAIL"
    }
    results["rule_reports"]["BR-06-INVENTORY-NON-NEGATIVITY"] = {
        "description": "stock quantities >= 0",
        "violations": neg_stock_viol,
        "status": "PASS" if neg_stock_viol == 0 else "FAIL"
    }
    if inv_reconcile_viol > 0:
        results["status"] = "FAIL"
        results["failures"].append(f"BR-05: {inv_reconcile_viol} inventory records fail conservation equation.")
    if neg_stock_viol > 0:
        results["status"] = "FAIL"
        results["failures"].append(f"BR-06: {neg_stock_viol} inventory records have negative stock.")
        
    # BR-07: Stockout Flag Alignment
    stockout_viol = int(((inventory_df["closing_stock"] == 0) != (inventory_df["stockout_flag"] == 1)).sum())
    results["rule_reports"]["BR-07-STOCKOUT-FLAG"] = {
        "description": "stockout_flag == (closing_stock == 0)",
        "violations": stockout_viol,
        "status": "PASS" if stockout_viol == 0 else "FAIL"
    }
    if stockout_viol > 0:
        results["status"] = "FAIL"
        results["failures"].append(f"BR-07: {stockout_viol} records have mismatched stockout_flag.")
        
    # BR-08: Product Cost & Selling Price Bounds
    prod_price_viol = int((products_df["cost_price"] <= 0).sum() + (products_df["selling_price"] <= 0).sum())
    selling_lt_cost = int((products_df["selling_price"] < products_df["cost_price"]).sum())
    results["rule_reports"]["BR-08-PRODUCT-PRICING"] = {
        "description": "cost_price > 0, selling_price > 0, selling_price >= cost_price",
        "violations": prod_price_viol + selling_lt_cost,
        "status": "PASS" if (prod_price_viol + selling_lt_cost) == 0 else "FAIL"
    }
    if prod_price_viol + selling_lt_cost > 0:
        results["status"] = "FAIL"
        results["failures"].append(f"BR-08: Product pricing violations: {prod_price_viol + selling_lt_cost}")
        
    # BR-09: Promotion Temporal Validity
    promo_win_viol = int((promotions_df["start_date"] > promotions_df["end_date"]).sum())
    # If order has promotion_id, order_date must fall within promotion window
    promo_orders = orders_df[orders_df["promotion_id"].notnull()].merge(
        promotions_df[["promotion_id", "start_date", "end_date"]],
        on="promotion_id",
        how="left"
    )
    order_promo_date_viol = int((
        (promo_orders["order_date"] < promo_orders["start_date"]) |
        (promo_orders["order_date"] > promo_orders["end_date"])
    ).sum())
    results["rule_reports"]["BR-09-PROMOTION-TEMPORAL"] = {
        "description": "start_date <= end_date and promo active on order_date",
        "violations": promo_win_viol + order_promo_date_viol,
        "status": "PASS" if (promo_win_viol + order_promo_date_viol) == 0 else "FAIL"
    }
    if promo_win_viol + order_promo_date_viol > 0:
        results["status"] = "FAIL"
        results["failures"].append(f"BR-09: Promotion date violations: {promo_win_viol + order_promo_date_viol}")
        
    # BR-10: Discount Bounds
    disc_bound_viol = int((
        (order_items_df["discount_pct"] < 0) | (order_items_df["discount_pct"] > max_discount_pct)
    ).sum())
    results["rule_reports"]["BR-10-DISCOUNT-BOUNDS"] = {
        "description": f"0.0 <= discount_pct <= {max_discount_pct}%",
        "violations": disc_bound_viol,
        "status": "PASS" if disc_bound_viol == 0 else "FAIL"
    }
    if disc_bound_viol > 0:
        results["status"] = "FAIL"
        results["failures"].append(f"BR-10: {disc_bound_viol} order items violate discount bounds.")
        
    # BR-11: Order Item Cost Price Validity
    item_cost_viol = int((order_items_df["cost_price"] <= 0).sum())
    results["rule_reports"]["BR-11-ITEM-COST-PRICE"] = {
        "description": "order_items.cost_price > 0",
        "violations": item_cost_viol,
        "status": "PASS" if item_cost_viol == 0 else "FAIL"
    }
    if item_cost_viol > 0:
        results["status"] = "FAIL"
        results["failures"].append(f"BR-11: {item_cost_viol} order items have cost_price <= 0.")
        
    # BR-12: Order Return & Refund Consistency
    returned_orders = orders_df[orders_df["order_status"] == "Returned"]
    non_returned_orders = orders_df[orders_df["order_status"] != "Returned"]
    
    # Check returned orders: refund_amount > 0 and return_date >= order_date
    ret_refund_viol = int((returned_orders["refund_amount"] <= 0).sum())
    ret_date_null_viol = int((returned_orders["return_date"].isnull()).sum())
    ret_date_earlier_viol = int((
        returned_orders["return_date"].dropna() < returned_orders["order_date"].loc[returned_orders["return_date"].dropna().index]
    ).sum())
    
    # Check non-returned orders: refund_amount == 0 and return_date is null
    non_ret_refund_viol = int((non_returned_orders["refund_amount"] != 0).sum())
    non_ret_date_viol = int((non_returned_orders["return_date"].notnull()).sum())
    
    total_ret_viol = ret_refund_viol + ret_date_null_viol + ret_date_earlier_viol + non_ret_refund_viol + non_ret_date_viol
    results["rule_reports"]["BR-12-RETURN-REFUND-CONSISTENCY"] = {
        "description": "Returned: refund > 0 & return_date >= order_date; Non-Returned: refund == 0 & return_date is null",
        "violations": total_ret_viol,
        "status": "PASS" if total_ret_viol == 0 else "FAIL"
    }
    if total_ret_viol > 0:
        results["status"] = "FAIL"
        results["failures"].append(f"BR-12: {total_ret_viol} orders violate return/refund consistency rules.")
        
    return results
