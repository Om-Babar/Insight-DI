"""Formal business rules and invariant definitions for InsightDI dataset generation."""

from typing import Dict, Any

BUSINESS_RULES_DOCS: Dict[str, Dict[str, str]] = {
    "BR-01-CUSTOMER-TEMPORAL": {
        "title": "Customer Registration Precedes First Order",
        "rule": "customer.registration_date <= min(order.order_date) for all orders of that customer.",
        "type": "Mandatory Hard Gate",
    },
    "BR-02-REFERENTIAL-INTEGRITY": {
        "title": "Zero Orphan Foreign Keys",
        "rule": "Every foreign key (customer_id, product_id, order_id, promotion_id) must resolve to an existing primary key.",
        "type": "Mandatory Hard Gate",
    },
    "BR-03-PRICE-CONSISTENCY": {
        "title": "Order Item Final Price Reconciliation",
        "rule": "final_price == round(unit_price * (1 - discount_pct / 100), 2) within 0.02 INR rounding tolerance.",
        "type": "Mandatory Hard Gate",
    },
    "BR-04-ORDER-TOTAL-RECONCILIATION": {
        "title": "Order Total Amount Reconciliation",
        "rule": "order.total_amount == round(sum(order_item.final_price * order_item.quantity), 2) within 0.05 INR tolerance.",
        "type": "Mandatory Hard Gate",
    },
    "BR-05-INVENTORY-CONSERVATION": {
        "title": "Daily Inventory Flow Conservation",
        "rule": "closing_stock == opening_stock + restocked_units - units_sold for every product on every date.",
        "type": "Mandatory Hard Gate",
    },
    "BR-06-INVENTORY-NON-NEGATIVITY": {
        "title": "Non-Negative Stock Balances",
        "rule": "opening_stock >= 0, units_sold >= 0, restocked_units >= 0, closing_stock >= 0.",
        "type": "Mandatory Hard Gate",
    },
    "BR-07-STOCKOUT-FLAG": {
        "title": "Stockout Indicator Alignment",
        "rule": "stockout_flag == (closing_stock == 0).",
        "type": "Mandatory Hard Gate",
    },
    "BR-08-PRODUCT-PRICING": {
        "title": "Product Cost and Selling Price Bounds",
        "rule": "cost_price > 0, selling_price > 0, and selling_price >= cost_price (unless marked loss-leader).",
        "type": "Mandatory Hard Gate",
    },
    "BR-09-PROMOTION-TEMPORAL": {
        "title": "Promotion Window Validity",
        "rule": "promotion.start_date <= promotion.end_date, and if order references promotion_id, order_date must fall within window.",
        "type": "Mandatory Hard Gate",
    },
    "BR-10-DISCOUNT-BOUNDS": {
        "title": "Discount Percentage Constraints",
        "rule": "0.0 <= discount_pct <= max_discount_pct.",
        "type": "Mandatory Hard Gate",
    },
    "BR-11-ITEM-COST-PRICE": {
        "title": "Order Item Historical Cost Price Validity",
        "rule": "order_items.cost_price > 0 for all historical items.",
        "type": "Mandatory Hard Gate",
    },
    "BR-12-RETURN-REFUND-CONSISTENCY": {
        "title": "Return and Refund Consistency",
        "rule": "If Returned: refund_amount > 0 and return_date >= order_date; If Not Returned: refund_amount == 0 and return_date is null.",
        "type": "Mandatory Hard Gate",
    },
}
