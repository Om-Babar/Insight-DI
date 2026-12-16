"""Level 2 Validation: Referential Integrity and Foreign Key Relationships (Hard Gate)."""

from typing import Dict, Any, List
import pandas as pd


def validate_referential_integrity(datasets: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """Validate that foreign key references contain zero orphan records.
    
    Returns:
        Dict with status (PASS/FAIL), total_references, valid_references, invalid_references.
    """
    results = {
        "status": "PASS",
        "level": "Level 2: Referential Integrity",
        "is_hard_gate": True,
        "relationship_reports": [],
        "failures": [],
    }
    
    # Define FK relationships: (child_table, child_col, parent_table, parent_col, nullable)
    relationships = [
        ("orders", "customer_id", "customers", "customer_id", False),
        ("orders", "promotion_id", "promotions", "promotion_id", True),
        ("order_items", "order_id", "orders", "order_id", False),
        ("order_items", "product_id", "products", "product_id", False),
        ("inventory", "product_id", "products", "product_id", False),
        ("competitors", "product_id", "products", "product_id", False),
    ]
    
    total_refs = 0
    total_invalid = 0
    
    for child_tbl, child_col, parent_tbl, parent_col, nullable in relationships:
        if child_tbl not in datasets or parent_tbl not in datasets:
            results["status"] = "FAIL"
            results["failures"].append(f"Tables {child_tbl} or {parent_tbl} missing for FK validation.")
            continue
            
        child_df = datasets[child_tbl]
        parent_df = datasets[parent_tbl]
        
        child_series = child_df[child_col]
        if nullable:
            child_series = child_series.dropna()
            
        num_refs = len(child_series)
        total_refs += num_refs
        
        parent_pks = set(parent_df[parent_col].dropna().unique())
        invalid_mask = ~child_series.isin(parent_pks)
        num_invalid = int(invalid_mask.sum())
        total_invalid += num_invalid
        
        report = {
            "relationship": f"{child_tbl}.{child_col} -> {parent_tbl}.{parent_col}",
            "total_references": num_refs,
            "valid_references": num_refs - num_invalid,
            "invalid_references": num_invalid,
            "nullable": nullable,
            "status": "PASS" if num_invalid == 0 else "FAIL"
        }
        results["relationship_reports"].append(report)
        
        if num_invalid > 0:
            results["status"] = "FAIL"
            results["failures"].append(
                f"Referential integrity failure: {num_invalid} orphan records in {child_tbl}.{child_col}"
            )
            
    results["summary"] = {
        "total_references": total_refs,
        "valid_references": total_refs - total_invalid,
        "invalid_references": total_invalid,
    }
    
    return results
