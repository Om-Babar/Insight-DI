from typing import Dict, List
import re
from functools import lru_cache

import numpy as np


def normalize(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


# Canonical signatures for dataset classification
CANONICAL_SIGNATURES: Dict[str, List[str]] = {
    "CUSTOMERS": [
        "customer_id",
        "age_group",
        "gender",
        "city",
        "state",
        "customer_segment",
        "loyalty_status",
        "preferred_payment_method",
        "registration_date",
    ],
    "PRODUCTS": [
        "product_id",
        "product_name",
        "category",
        "brand",
        "cost_price",
        "selling_price",
        "current_stock",
        "reorder_level",
        "rating",
    ],
    "ORDER_ITEMS": [
        "order_item_id", "order_id", "product_id", "quantity",
        "unit_price", "cost_price", "discount_pct", "final_price",
    ],
    "SALES": [
        "order_id",
        "customer_id",
        "order_date",
        "order_status",
        "channel",
        "payment_method",
        "promotion_id",
        "total_amount",
        "refund_amount",
        "return_date",
    ],
    "INVENTORY": [
        "inventory_id",
        "product_id",
        "date",
        "opening_stock",
        "units_sold",
        "restocked_units",
        "closing_stock",
        "stockout_flag",
    ],
    "MARKETING": [
        "marketing_id",
        "date",
        "channel",
        "spend",
        "impressions",
        "clicks",
        "conversions",
    ],
    "COMPETITORS": [
        "competitor_id",
        "date",
        "product_id",
        "competitor_name",
        "competitor_price",
        "competitor_discount",
        "competitor_rating",
        "availability",
    ],
    "PROMOTIONS": [
        "promotion_id",
        "promotion_name",
        "start_date",
        "end_date",
        "discount_pct",
        "promotion_type",
        "festival",
    ],
}

# Synonyms for intelligent column mapping
SYNONYM_MAP: Dict[str, List[str]] = {
    "order_item_id": ["line_id", "line_item_id"],
    "quantity": ["qty", "units"],
    "unit_price": ["price_per_unit"],
    "discount_pct": ["discount_percent"],
    "final_price": ["net_unit_price"],
    "promotion_id": ["promo_id"],
    # Customer fields
    "customer_id": ["buyer_code", "cust_id", "cust_no", "customer_no", "client_id", "user_id", "id", "customer", "customerid"],
    "customer_segment": ["segment", "customer_type", "tier", "group", "user_segment", "cohort"],
    "loyalty_status": ["loyalty_tier", "loyalty", "membership", "tier_level"],
    "preferred_payment_method": ["payment_pref", "payment_method", "payment_type", "payment_mode"],
    "registration_date": ["signup_date", "date_joined", "created_at", "registered_on", "reg_date", "join_date", "signup"],
    "city": ["town", "location_city", "customer_city", "city_name"],
    "state": ["province", "region", "customer_state", "state_name"],
    "gender": ["sex"],
    "age_group": ["age", "age_bracket", "age_range"],

    # Product fields
    "product_id": ["sku", "item_id", "prod_id", "product_code", "item_code", "productid"],
    "product_name": ["title", "item_name", "product_title", "description", "name", "item_title", "item_desc"],
    "category": ["dept", "department", "product_category", "cat"],
    "brand": ["manufacturer", "make", "brand_name", "vendor"],
    "cost_price": ["cost", "unit_cost", "purchase_price", "cogs", "wholesale_price", "buying_price"],
    "selling_price": ["price", "unit_price", "sale_price", "mrp", "retail_price", "list_price"],
    "current_stock": ["stock", "qty_available", "inventory_level", "quantity", "units_in_stock", "stock_quantity", "stock_qty"],
    "reorder_level": ["reorder_point", "min_stock", "threshold", "buffer_level", "safety_stock"],
    "rating": ["stars", "score", "avg_rating", "product_rating"],

    # Order fields
    "order_id": ["order_no", "invoice_no", "transaction_id", "order_number", "orderid", "txn_id"],
    "order_date": ["purchase_dt", "date", "transaction_date", "purchase_date", "created_at", "orderdate", "placed_at"],
    "order_status": ["status", "fulfillment_status", "delivery_status"],
    "channel": ["sales_channel", "source", "platform", "store"],
    "total_amount": ["order_value", "revenue", "order_total", "amount", "total_price", "sales_amount", "grand_total", "total"],
    "refund_amount": ["refund", "return_amount", "refunded"],
    "return_date": ["refund_date", "returned_at", "return_time"],

    # Inventory fields
    "opening_stock": ["start_stock", "beginning_inventory", "open_units"],
    "units_sold": ["sold_qty", "qty_sold", "units_out"],
    "restocked_units": ["restock", "units_in", "received_units", "restock_qty"],
    "closing_stock": ["end_stock", "ending_inventory", "final_stock"],
    "stockout_flag": ["out_of_stock", "is_stockout", "stockout"],

    # Marketing fields
    "spend": ["ad_spend", "cost", "marketing_spend", "budget_spent", "expenses"],
    "impressions": ["views", "ad_views", "impr"],
    "clicks": ["ad_clicks", "tap_count"],
    "conversions": ["leads", "sales_count", "acquisitions", "orders_generated"],

    # Competitor fields
    "competitor_name": ["competitor", "seller_name", "vendor_name", "rival"],
    "competitor_price": ["comp_price", "market_price", "rival_price", "external_price"],
    "competitor_discount": ["comp_discount", "market_discount"],
    "competitor_rating": ["comp_rating", "market_rating"],
    "availability": ["stock_status", "in_stock", "available"],
}


def _tokens(label):
    return set(re.findall(r"[a-z0-9]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", label).lower()))


@lru_cache(maxsize=1)
def _semantic_space():
    """Latent semantic analysis over local field descriptions and synonyms."""
    names = sorted({name for schema in CANONICAL_SIGNATURES.values() for name in schema})
    documents = [_tokens(" ".join([name, *SYNONYM_MAP.get(name, [])])) for name in names]
    vocab = sorted(set.union(*documents))
    matrix = np.array([[word in doc for word in vocab] for doc in documents], dtype=float)
    idf = np.log((1 + len(names)) / (1 + matrix.sum(axis=0))) + 1
    matrix *= idf
    matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
    _, _, axes = np.linalg.svd(matrix, full_matrices=False)
    basis = axes[:40].T
    return names, vocab, idf, basis, matrix @ basis


def semantic_hint(header, fields):
    names, vocab, idf, basis, vectors = _semantic_space()
    tokens = _tokens(header)
    query = (np.array([word in tokens for word in vocab]) * idf) @ basis
    scores = vectors @ query / np.maximum(1e-10, np.linalg.norm(vectors, axis=1) * np.linalg.norm(query))
    ranked = sorted(((scores[i], name) for i, name in enumerate(names) if name in fields), reverse=True)
    if ranked and ranked[0][0] >= 0.45 and (len(ranked) == 1 or ranked[0][0] - ranked[1][0] > 0.1):
        return ranked[0][1]
    return None


def suggest_fields(headers, fields):
    """Rank unseen headers by 3-nearest neighbours over labeled character trigrams."""
    def grams(label):
        token = "^" + normalize(label) + "$"
        return {token[i:i+3] for i in range(len(token) - 2)}

    examples = [(grams(label), field) for field in sorted(fields)
                for label in {field, *SYNONYM_MAP.get(field, [])}]
    suggestions = {}
    for header in headers:
        query = grams(header)
        neighbors = sorted(((len(query & x) / max(1, len(query | x)), field)
                            for x, field in examples), reverse=True)[:3]
        votes = {}
        for similarity, field in neighbors:
            if similarity >= 0.25:
                votes[field] = votes.get(field, 0) + similarity
        if hint := semantic_hint(header, fields):
            suggestions[header] = hint
        elif votes:
            suggestions[header] = max(votes, key=votes.get)
    return suggestions
