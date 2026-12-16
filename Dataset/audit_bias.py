"""Command-line bias, diversity and representation audit runner for InsightDI.

Usage:
    python audit_bias.py --dataset-dir output/final
    python audit_bias.py --dataset-dir output/prototype
"""

import argparse
from pathlib import Path
import sys
import pandas as pd

from dataset_generator.validation.bias_audit import audit_dataset_bias

TABLE_NAMES = ["customers", "products", "orders", "order_items"]


def main():
    parser = argparse.ArgumentParser(description="InsightDI Dataset Bias & Representation Audit")
    parser.add_argument("--dataset-dir", type=str, default="output/final",
                        help="Path to directory containing dataset CSV files")
    args = parser.parse_args()

    data_dir = Path(args.dataset_dir)
    if not data_dir.exists():
        print(f"[ERROR] Directory not found: {data_dir}")
        sys.exit(1)

    print(f"Loading tables for bias audit from {data_dir.resolve()}...")
    datasets = {}
    for tbl in TABLE_NAMES:
        csv_file = data_dir / f"{tbl}.csv"
        if not csv_file.exists():
            print(f"[ERROR] Required dataset file missing: {csv_file}")
            sys.exit(1)
        datasets[tbl] = pd.read_csv(csv_file)

    print("\nExecuting comprehensive demographic and outcome bias audit...")
    report = audit_dataset_bias(datasets, output_dir=data_dir)

    print("\n" + "=" * 68)
    print(" INSIGHTDI REPRESENTATION & BIAS AUDIT REPORT")
    print("=" * 68)
    print(f"\n[DISCLAIMER]\n{report['disclaimer']}\n")

    print("-" * 68)
    print(" DEMOGRAPHIC & BEHAVIORAL REPRESENTATION")
    print("-" * 68)
    for dim, prof in report["demographic_representation"].items():
        print(f"\n* Dimension: {dim.upper()} (Categories: {prof['unique_categories']}, Shannon Diversity: {prof['diversity_index']})")
        top_cats = sorted(prof["percentages"].items(), key=lambda x: x[1], reverse=True)[:5]
        for cat, pct in top_cats:
            print(f"    - {cat:<30}: {pct}%")

    print("\n" + "-" * 68)
    print(" OUTCOME DISPARITIES & CROSS-TABULATIONS")
    print("-" * 68)
    for dim, vals in report["outcome_disparities"].items():
        print(f"\n* Metric: {dim}")
        for k, v in vals.items():
            print(f"    - {k:<30}: {v}")

    print("\n" + "-" * 68)
    print(" GENERATOR ASSUMPTIONS & TRANSPARENCY WARNINGS")
    print("-" * 68)
    for w in report["generator_assumptions_and_warnings"]:
        print(f"  [!] {w['dimension']}: {w['warning']}")
        print(f"      Impact: {w['impact']}")

    print("\n" + "=" * 68)
    print(f"Audit report saved to: {data_dir / 'bias_audit.json'}")


if __name__ == "__main__":
    main()
