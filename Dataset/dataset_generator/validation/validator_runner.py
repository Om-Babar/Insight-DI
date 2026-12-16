"""Unified Validation Runner for InsightDI Synthetic Datasets.

Enforces:
- Hard Gates: Schema (L1), Referential Integrity (L2), Business Rules (L3).
  Any violation here is a hard failure!
- Advisory Metrics: Statistical, Relational & Seasonality fidelity (L4-L7).
  Calculates distributions, correlation, and lift without simplistic 100% hard fail.
"""

from typing import Dict, Any, Tuple
import json
from pathlib import Path
import pandas as pd

from dataset_generator.config.parameters import DatasetConfig
from dataset_generator.validation.schema_validation import validate_schema
from dataset_generator.validation.relational_validation import validate_referential_integrity
from dataset_generator.validation.business_validation import validate_business_rules
from dataset_generator.validation.statistical_validation import evaluate_statistical_fidelity


def run_full_validation(
    datasets: Dict[str, pd.DataFrame],
    config: DatasetConfig,
    output_dir: Path = None
) -> Tuple[bool, Dict[str, Any], Dict[str, Any]]:
    """Run all validation levels.
    
    Args:
        datasets: Dict of table names to DataFrames.
        config: DatasetConfig instance.
        output_dir: Optional directory to persist JSON reports.
        
    Returns:
        Tuple of (hard_gates_passed, validation_report, statistical_report).
    """
    # 1. Hard Gates
    l1_res = validate_schema(datasets)
    l2_res = validate_referential_integrity(datasets)
    l3_res = validate_business_rules(datasets, max_discount_pct=config.max_discount_pct)
    
    hard_gates_passed = (
        l1_res["status"] == "PASS" and
        l2_res["status"] == "PASS" and
        l3_res["status"] == "PASS"
    )
    
    validation_report = {
        "overall_status": "PASS" if hard_gates_passed else "FAIL",
        "hard_gates_passed": hard_gates_passed,
        "levels": {
            "level_1_schema": l1_res,
            "level_2_referential_integrity": l2_res,
            "level_3_business_rules": l3_res,
        },
        "all_hard_gate_failures": (
            l1_res.get("failures", []) +
            l2_res.get("failures", []) +
            l3_res.get("failures", [])
        )
    }
    
    # 2. Advisory Statistical & Relational Evaluation
    statistical_report = evaluate_statistical_fidelity(datasets, config)
    
    # 3. Save reports if output directory provided
    if output_dir:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        with open(output_dir / "validation_report.json", "w") as f:
            json.dump(validation_report, f, indent=2)
            
        with open(output_dir / "statistical_report.json", "w") as f:
            json.dump(statistical_report, f, indent=2)
            
    return hard_gates_passed, validation_report, statistical_report
