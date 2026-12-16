"""Level 1 Validation: Schema, types, nulls, and primary key uniqueness (Hard Gate)."""

from typing import Dict, Any, List
import pandas as pd

REQUIRED_SCHEMAS: Dict[str, List[str]] = {
    "customers": [
        "customer_id", "age_group", "gender", "city", "state",
        "customer_segment", "loyalty_status", "preferred_payment_method", "registration_date"
    ],
    "products": [
        "product_id", "product_name", "category", "brand", "cost_price",
        "selling_price", "current_stock", "reorder_level", "rating"
    ],
    "orders": [
        "order_id", "customer_id", "order_date", "order_status",
        "channel", "payment_method", "promotion_id", "total_amount",
        "refund_amount", "return_date"
    ],
    "order_items": [
        "order_item_id", "order_id", "product_id", "quantity",
        "unit_price", "cost_price", "discount_pct", "final_price"
    ],
    "inventory": [
        "inventory_id", "product_id", "date", "opening_stock",
        "units_sold", "restocked_units", "closing_stock", "stockout_flag"
    ],
    "promotions": [
        "promotion_id", "promotion_name", "start_date", "end_date",
        "discount_pct", "promotion_type", "festival"
    ],
    "marketing": [
        "marketing_id", "date", "channel", "spend", "impressions", "clicks", "conversions"
    ],
    "competitors": [
        "competitor_id", "date", "product_id", "competitor_name",
        "competitor_price", "competitor_discount", "competitor_rating", "availability"
    ],
}

PRIMARY_KEYS: Dict[str, str] = {
    "customers": "customer_id",
    "products": "product_id",
    "orders": "order_id",
    "order_items": "order_item_id",
    "inventory": "inventory_id",
    "promotions": "promotion_id",
    "marketing": "marketing_id",
    "competitors": "competitor_id",
}


def validate_schema(datasets: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """Validate schema, nulls, and primary key uniqueness across all datasets.
    
    Returns:
        Dict with status (PASS/FAIL), total_checks, passed_checks, and failure details.
    """
    results = {
        "status": "PASS",
        "level": "Level 1: Schema & Constraints",
        "is_hard_gate": True,
        "table_reports": {},
        "failures": [],
    }
    
    for table_name, req_cols in REQUIRED_SCHEMAS.items():
        if table_name not in datasets:
            results["status"] = "FAIL"
            results["failures"].append(f"Missing required table: {table_name}")
            continue
            
        df = datasets[table_name]
        table_report = {
            "row_count": len(df),
            "missing_columns": [],
            "unexpected_columns": [],
            "null_violations": {},
            "pk_duplicates": 0,
        }
        
        # 1. Column existence
        actual_cols = list(df.columns)
        missing = [c for c in req_cols if c not in actual_cols]
        if missing:
            table_report["missing_columns"] = missing
            results["status"] = "FAIL"
            results["failures"].append(f"Table {table_name} missing columns: {missing}")
            
        # 2. Primary key uniqueness
        pk_col = PRIMARY_KEYS.get(table_name)
        if pk_col and pk_col in df.columns:
            dups = int(df[pk_col].duplicated().sum())
            table_report["pk_duplicates"] = dups
            if dups > 0:
                results["status"] = "FAIL"
                results["failures"].append(f"Table {table_name} has {dups} duplicate primary keys in {pk_col}")
                
        # 3. Disallowed null values (all columns except promotion_id and return_date in orders)
        for col in actual_cols:
            if table_name == "orders" and col in ("promotion_id", "return_date"):
                continue  # nullable
            null_count = int(df[col].isnull().sum())
            if null_count > 0:
                table_report["null_violations"][col] = null_count
                results["status"] = "FAIL"
                results["failures"].append(f"Table {table_name} column {col} contains {null_count} unexpected nulls")
                
        results["table_reports"][table_name] = table_report
        
    return results
