"""Command-line utility benchmark runner for InsightDI synthetic datasets.

Usage:
    python benchmark_dataset.py --dataset-dir output/prototype
    python benchmark_dataset.py --dataset-dir output/final
"""

import argparse
from pathlib import Path
import sys

import pandas as pd

from dataset_generator.benchmarking.utility_benchmark import run_utility_benchmarks

TABLE_NAMES = [
    "customers", "products", "orders", "order_items",
    "inventory", "promotions", "marketing", "competitors"
]


def main():
    parser = argparse.ArgumentParser(description="InsightDI Dataset Utility Benchmarking")
    parser.add_argument("--dataset-dir", type=str, default="output/prototype",
                        help="Path to directory containing dataset CSV files")
    args = parser.parse_args()

    data_dir = Path(args.dataset_dir)
    if not data_dir.exists():
        print(f"[ERROR] Directory not found: {data_dir}")
        sys.exit(1)

    print(f"Loading datasets for utility benchmarking from {data_dir.resolve()}...")
    datasets = {}
    for tbl in TABLE_NAMES:
        csv_file = data_dir / f"{tbl}.csv"
        if not csv_file.exists():
            print(f"[ERROR] Required dataset file missing: {csv_file}")
            sys.exit(1)
        datasets[tbl] = pd.read_csv(csv_file)

    print("\nExecuting analytical utility benchmark suite...")
    report = run_utility_benchmarks(datasets, output_dir=data_dir)

    print("\n" + "=" * 65)
    print(" INSIGHTDI UTILITY BENCHMARK REPORT")
    print("=" * 65)

    # 1. Forecasting Models
    fc = report["benchmarks"]["demand_forecasting"]
    print(f"\n[1] Demand Forecasting Utility ({fc.get('task', 'Forecasting')})")
    if fc.get("status") == "COMPLETED":
        models = fc.get("models", {})
        print(f"    Horizon: {fc.get('horizon_days')} test days | Mean Daily Test Revenue: {fc.get('mean_test_daily_revenue')} INR")
        print("    " + "-" * 58)
        print(f"    {'Model':<18} {'R² Score':<12} {'MAE (INR)':<14} {'RMSE (INR)':<14}")
        print("    " + "-" * 58)
        for m_name, m_metrics in models.items():
            r2_val = m_metrics.get("r2_score")
            r2_str = f"{r2_val:.4f}" if r2_val is not None else "N/A"
            mae_val = m_metrics.get("mae")
            mae_str = f"{mae_val:.2f}" if mae_val is not None else "N/A"
            rmse_val = m_metrics.get("rmse")
            rmse_str = f"{rmse_val:.2f}" if rmse_val is not None else "N/A"
            print(f"    {m_name:<18} {r2_str:<12} {mae_str:<14} {rmse_str:<14}")
        print("    " + "-" * 58)
        rf_imp = models.get("Random_Forest", {}).get("feature_importances", {})
        print(f"    RF Feature Importances: {rf_imp}")
        print(f"    Signal Captured       : {'YES (Sufficient predictive structure)' if fc.get('learnable_signal') else 'WEAK'}")
        if "lstm_limitations_note" in fc:
            print(f"    Note on Deep Models   : {fc['lstm_limitations_note']}")
    else:
        print(f"    Status: {fc.get('status')} - {fc.get('message')}")

    # 2. Segmentation
    seg = report["benchmarks"]["customer_segmentation"]
    print(f"\n[2] Customer Segmentation Utility ({seg.get('task', 'Segmentation')})")
    if seg.get("status") == "COMPLETED":
        m = seg["metrics"]
        print(f"    Silhouette Score   : {m['silhouette_score']}")
        print(f"    Inertia            : {m['inertia']}")
        print(f"    Cluster Separation : {'VIABLE (Distinct behavioral clusters)' if seg.get('cluster_separation_viable') else 'LOW SEPARATION'}")
    else:
        print(f"    Status: {seg.get('status')} - {seg.get('message')}")

    print("\n" + "=" * 65)
    print(f"Utility report persisted to: {data_dir / 'utility_report.json'}")


if __name__ == "__main__":
    main()
