"""Command-line entry point to generate the InsightDI synthetic dataset.

Usage:
    python generate_dataset.py --mode prototype
    python generate_dataset.py --mode final
    python generate_dataset.py --customers 100 --products 50 --orders 1000 --seed 42
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from dataset_generator.config.parameters import DatasetConfig
from dataset_generator.generators import (
    generate_customers,
    generate_products,
    generate_promotions,
    generate_competitors,
    generate_marketing,
    generate_orders_and_items,
    generate_inventory,
)
from dataset_generator.validation.validator_runner import run_full_validation
from dataset_generator.validation.bias_audit import audit_dataset_bias
from dataset_generator.benchmarking.utility_benchmark import run_utility_benchmarks
from dataclasses import asdict


def main():
    parser = argparse.ArgumentParser(description="InsightDI Synthetic Dataset Generator")
    parser.add_argument("--mode", choices=["prototype", "final", "custom"], default="prototype",
                        help="Preset mode (prototype: 100 cust / 50 prod / 1000 ord; final: 1000 cust / 200 prod / 20000 ord)")
    parser.add_argument("--customers", type=int, default=None, help="Override number of customers")
    parser.add_argument("--products", type=int, default=None, help="Override number of products")
    parser.add_argument("--orders", type=int, default=None, help="Override number of orders")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic random seed")
    parser.add_argument("--start-date", type=str, default="2024-01-01", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", type=str, default="2024-12-31", help="End date (YYYY-MM-DD)")
    parser.add_argument("--output-dir", type=str, default=None, help="Custom output directory")
    parser.add_argument("--skip-validation", action="store_true", help="Skip automatic validation after generation")

    args = parser.parse_args()

    # Determine presets
    if args.mode == "prototype":
        cust_cnt = 100
        prod_cnt = 50
        ord_cnt = 1000
        out_dir = Path("output/prototype")
        version = "v0.1.0-prototype"
    elif args.mode == "final":
        cust_cnt = 5000
        prod_cnt = 500
        ord_cnt = 100000
        out_dir = Path("output/final_v2")
        version = "v2.0.0"
    else:
        cust_cnt = args.customers or 100
        prod_cnt = args.products or 50
        ord_cnt = args.orders or 1000
        out_dir = Path("output/custom")
        version = "v0.1.0-custom"

    # Command-line overrides
    if args.customers:
        cust_cnt = args.customers
    if args.products:
        prod_cnt = args.products
    if args.orders:
        ord_cnt = args.orders
    if args.output_dir:
        out_dir = Path(args.output_dir)

    if out_dir.resolve() == (Path(__file__).resolve().parent / "output/final").resolve():
        parser.error("The original simulation is archived. Choose another output directory.")
    config = DatasetConfig(
        random_seed=args.seed,
        generator_version=version,
        num_customers=cust_cnt,
        num_products=prod_cnt,
        num_orders=ord_cnt,
        start_date=args.start_date,
        end_date=args.end_date,
    )

    print(f"================================================================")
    print(f" InsightDI Synthetic Dataset Generator ({config.generator_version})")
    print(f"================================================================")
    print(f" Seed        : {config.random_seed}")
    print(f" Date Range  : {config.start_date} to {config.end_date}")
    print(f" Scale Target: {config.num_customers} Customers | {config.num_products} Products | {config.num_orders} Orders")
    print(f" Output Dir  : {out_dir.resolve()}\n")

    # Set deterministic random generator
    rng = np.random.default_rng(config.random_seed)

    # 1. Customers
    print("[1/7] Generating customers...")
    customers_df = generate_customers(config, rng)
    print(f"      -> {len(customers_df)} customers generated.")

    # 2. Products
    print("[2/7] Generating products...")
    products_df = generate_products(config, rng)
    print(f"      -> {len(products_df)} products generated.")

    # 3. Promotions
    print("[3/7] Generating promotions...")
    promotions_df = generate_promotions(config, rng)
    print(f"      -> {len(promotions_df)} promotions generated.")

    # 4. Competitors
    print("[4/7] Generating competitor intelligence observations...")
    competitors_df = generate_competitors(config, products_df, promotions_df, rng)
    print(f"      -> {len(competitors_df)} competitor observations generated.")

    # 5. Marketing
    print("[5/7] Generating marketing activities...")
    marketing_df = generate_marketing(config, promotions_df, rng)
    print(f"      -> {len(marketing_df)} marketing channel-day records generated.")

    # 6. Orders and Order Items (via Central DemandEngine)
    print("[6/7] Simulating market demand, orders and item baskets...")
    orders_df, order_items_df = generate_orders_and_items(
        config, customers_df, products_df, promotions_df, competitors_df, marketing_df, rng
    )
    print(f"      -> {len(orders_df)} orders & {len(order_items_df)} order items generated.")

    # 7. Inventory
    print("[7/7] Simulating daily inventory flow & reconciling stock...")
    inventory_df, updated_products_df = generate_inventory(
        config, products_df, orders_df, order_items_df, rng
    )
    print(f"      -> {len(inventory_df)} daily inventory snapshots generated.")

    # Assembly
    datasets = {
        "customers": customers_df,
        "products": updated_products_df,
        "orders": orders_df,
        "order_items": order_items_df,
        "inventory": inventory_df,
        "promotions": promotions_df,
        "marketing": marketing_df,
        "competitors": competitors_df,
    }

    # Save to output directory
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"\nWriting CSV files to {out_dir}...")
    for name, df in datasets.items():
        file_path = out_dir / f"{name}.csv"
        df.to_csv(file_path, index=False)
        print(f"  + {file_path.name} ({len(df):,} rows)")

    # Save metadata & summary
    metadata = {
        "dataset_name": "InsightDI_Synthetic_Ecommerce_SME_Dataset",
        "version": config.generator_version,
        "generation_date_utc": datetime.now(timezone.utc).isoformat(),
        "random_seed": config.random_seed,
        "date_range": {
            "start_date": config.start_date,
            "end_date": config.end_date,
        },
        "table_row_counts": {k: len(v) for k, v in datasets.items()},
        "generation_method": "Rule-Based + Multi-Factor Stochastic Demand Simulation",
        "assumptions_reference": "docs/assumptions.md",
    }
    with open(out_dir / "dataset_metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)
    print("  + dataset_metadata.json")

    # Save complete configuration object
    with open(out_dir / "final_generation_config.json", "w") as f:
        json.dump(asdict(config), f, indent=2)
    print("  + final_generation_config.json")

    # Run validation
    if not args.skip_validation:
        print("\nExecuting multi-level validation suite...")
        passed, val_rep, stat_rep = run_full_validation(datasets, config, output_dir=out_dir)
        print(f"  -> Hard Gates Passed: {passed}")
        print(f"  -> Validation report saved: {out_dir / 'validation_report.json'}")
        print(f"  -> Statistical report saved: {out_dir / 'statistical_report.json'}")

        print("\nExecuting demographic & outcome representation bias audit...")
        bias_rep = audit_dataset_bias(datasets, output_dir=out_dir)
        print(f"  -> Bias audit saved: {out_dir / 'bias_audit.json'}")

        print("\nExecuting downstream ML utility benchmarking (RF, XGBoost, ARIMA, K-Means)...")
        util_rep = run_utility_benchmarks(datasets, output_dir=out_dir)
        print(f"  -> Utility benchmark report saved: {out_dir / 'utility_report.json'}")

        if not passed:
            print("\n[ERROR] Mandatory validation hard gates failed:")
            for fail in val_rep.get("all_hard_gate_failures", []):
                print(f"  - {fail}")
            sys.exit(1)
        else:
            print("\n[SUCCESS] All mandatory schema, referential, and business rule gates PASSED 100%!")

    print(f"\nDone! Dataset generation and audit complete in {out_dir}.")


if __name__ == "__main__":
    main()
