"""Command-line validation runner for InsightDI synthetic datasets.

Usage:
    python validate_dataset.py --dataset-dir output/prototype
    python validate_dataset.py --dataset-dir output/final
"""

import argparse
import json
from pathlib import Path
import sys

import pandas as pd

from dataset_generator.config.parameters import DatasetConfig
from dataset_generator.validation.validator_runner import run_full_validation

TABLE_NAMES = [
    "customers", "products", "orders", "order_items",
    "inventory", "promotions", "marketing", "competitors"
]


def main():
    parser = argparse.ArgumentParser(description="InsightDI Dataset Validator")
    parser.add_argument("--dataset-dir", type=str, default="output/prototype",
                        help="Path to directory containing dataset CSV files")
    args = parser.parse_args()

    data_dir = Path(args.dataset_dir)
    if not data_dir.exists():
        print(f"[ERROR] Directory not found: {data_dir}")
        sys.exit(1)

    print(f"Loading datasets from {data_dir.resolve()}...")
    datasets = {}
    for tbl in TABLE_NAMES:
        csv_file = data_dir / f"{tbl}.csv"
        if not csv_file.exists():
            print(f"[ERROR] Required dataset file missing: {csv_file}")
            sys.exit(1)
        datasets[tbl] = pd.read_csv(csv_file)
        print(f"  - Loaded {tbl}.csv ({len(datasets[tbl]):,} rows)")

    config = DatasetConfig()
    print("\nRunning comprehensive validation checks...")
    passed, val_rep, stat_rep = run_full_validation(datasets, config, output_dir=data_dir)

    print("\n" + "=" * 65)
    print(" INSIGHTDI VALIDATION SUMMARY")
    print("=" * 65)
    for lvl_key, lvl_res in val_rep["levels"].items():
        name = lvl_res.get("level", lvl_key)
        status = lvl_res.get("status", "UNKNOWN")
        is_hard = lvl_res.get("is_hard_gate", False)
        gate_str = "[HARD GATE]" if is_hard else "[ADVISORY]"
        print(f"  {name:<45} {gate_str:<12} : {status}")

    print("-" * 65)
    print(" ADVISORY STATISTICAL & UTILITY SIGNALS")
    print("-" * 65)
    adv = stat_rep.get("advisory_checks", {})
    for k, v in adv.items():
        p_str = "PASS" if v.get("advisory_pass") else "NOTE"
        print(f"  {k:<45} [METRIC]     : {p_str} (details: {v})")

    print("=" * 65)

    if not passed:
        print("\n[FAILED] One or more mandatory validation hard gates failed:")
        for fail in val_rep.get("all_hard_gate_failures", []):
            print(f"  - {fail}")
        sys.exit(1)
    else:
        print("\n[PASSED] All mandatory validation hard gates passed 100%!")
        sys.exit(0)


if __name__ == "__main__":
    main()
