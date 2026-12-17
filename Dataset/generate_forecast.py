"""Build offline forecasting data. Never loads or writes the application database."""
from pathlib import Path
from dataclasses import asdict
import json
import numpy as np
from dataset_generator.config.parameters import DatasetConfig
from dataset_generator.generators import (
    generate_customers, generate_products, generate_promotions, generate_competitors,
    generate_marketing, generate_orders_and_items, generate_inventory,
)
from dataset_generator.validation.validator_runner import run_full_validation

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'forecast_offline'


def main(seed=137, output=OUT):
    cfg = DatasetConfig(random_seed=seed, generator_version='forecast-1',
                        num_customers=5000, num_products=500, num_orders=300000,
                        start_date='2021-01-01', end_date='2023-12-31')
    rng = np.random.default_rng(cfg.random_seed)
    customers = generate_customers(cfg, rng)
    products = generate_products(cfg, rng)
    promotions = generate_promotions(cfg, rng)
    competitors = generate_competitors(cfg, products, promotions, rng)
    marketing = generate_marketing(cfg, promotions, rng)
    print('Generating orders')
    orders, items = generate_orders_and_items(
        cfg, customers, products, promotions, competitors, marketing, rng)
    print('Generating inventory')
    inventory, products = generate_inventory(cfg, products, orders, items, rng)
    tables = dict(customers=customers, products=products, promotions=promotions,
                  competitors=competitors, marketing=marketing, orders=orders,
                  order_items=items, inventory=inventory)
    raw = output / 'raw'
    raw.mkdir(parents=True, exist_ok=True)
    for name, frame in tables.items():
        frame.to_csv(raw / f'{name}.csv', index=False)
    (output / 'config.json').write_text(json.dumps(asdict(cfg), indent=2))
    print('Validating')
    passed, report, _ = run_full_validation(tables, cfg, output_dir=output)
    if not passed:
        raise ValueError(report['all_hard_gate_failures'])
    print('Passed')


if __name__ == '__main__':
    main()
