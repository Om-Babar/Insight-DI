# InsightDI Synthetic Dataset Generator

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![Validation Gates](https://img.shields.io/badge/Validation%20Gates-Passed%20100%25-brightgreen.svg)]()
[![License](https://img.shields.io/badge/license-Academic%20Use-lightgrey.svg)]()

A reproducible, relationally consistent, and statistically sound synthetic Indian e-commerce SME dataset generator designed for the **InsightDI Decision Intelligence Platform**.

---

## 1. Project Purpose & 8-Table Relational Schema

The dataset simulates a full operational year of an Indian E-Commerce Small and Medium Enterprise (SME), producing 8 interconnected relational tables:
1. **`customers.csv`**: `customer_id`, `age_group`, `gender`, `city`, `state`, `customer_segment`, `loyalty_status`, `preferred_payment_method`, `registration_date`.
2. **`products.csv`**: `product_id`, `product_name`, `category`, `brand`, `cost_price`, `selling_price`, `current_stock`, `reorder_level`, `rating`.
3. **`orders.csv`**: `order_id`, `customer_id`, `order_date`, `order_status`, `channel`, `payment_method`, `promotion_id`, `total_amount`, `refund_amount`, `return_date`.
4. **`order_items.csv`**: `order_item_id`, `order_id`, `product_id`, `quantity`, `unit_price`, `cost_price`, `discount_pct`, `final_price`.
5. **`inventory.csv`**: `inventory_id`, `product_id`, `date`, `opening_stock`, `units_sold`, `restocked_units`, `closing_stock`, `stockout_flag`.
6. **`promotions.csv`**: `promotion_id`, `promotion_name`, `start_date`, `end_date`, `discount_pct`, `promotion_type`, `festival`.
7. **`marketing.csv`**: `marketing_id`, `date`, `channel`, `spend`, `impressions`, `clicks`, `conversions`.
8. **`competitors.csv`**: `competitor_id`, `date`, `product_id`, `competitor_name`, `competitor_price`, `competitor_discount`, `competitor_rating`, `availability`.

> [!NOTE]
> In accordance with clean relational database normalization, derived analytical metrics (gross profit, margins, CLV, AOV, forecasts) are **not stored as raw columns**. They are computed dynamically by downstream InsightDI modules from `final_price`, `cost_price`, `quantity`, and `refund_amount`.

---

## 2. Quickstart & CLI Commands

### 1. Generate Small Prototype Dataset (v0.1)
Generates 100 customers, 50 products, and 1,000 orders:
```bash
python generate_dataset.py --mode prototype
```
Output is saved to `output/prototype/` with CSVs and validation reports.

### 2. Run Comprehensive Validation Suite
Validates schema, zero orphan foreign keys, pricing equations, return/refund consistency, and inventory conservation:
```bash
python validate_dataset.py --dataset-dir output/prototype
```

### 3. Run Analytical Utility Benchmarking
Evaluates downstream analytical utility (Sales Forecasting & Customer Segmentation):
```bash
python benchmark_dataset.py --dataset-dir output/prototype
```

### 4. Custom Configuration & Full Dataset
```bash
python generate_dataset.py --customers 1000 --products 200 --orders 20000 --seed 42 --output-dir output/final
```

---

## 3. Architecture & Central Demand Simulation

Order generation is driven by the central `DemandEngine` (`dataset_generator/generators/demand_engine.py`), connecting:
- **Seasonality**: Verified 2024 Indian festival calendar, weekend demand surges, Q4 festive quarter lift.
- **Promotions**: Non-linear demand elasticity during active promotional windows.
- **Competitor Relative Pricing**: Microeconomic price elasticity based on our price relative to observed competitor net price.
- **Marketing Awareness**: Daily multi-channel ad spend creates an awareness and traffic lift factor.
- **Customer Behavioral Segments**: Differential price sensitivity and festival affinities across Budget, Regular, Loyal, Occasional, and High Value customers.
- **Physical Inventory Reconciliation**: Daily opening and closing stock strictly reconcile with items sold.
- **Return & Refund Lifecycle**: Returns trigger refunds and return timestamps within a configurable return window without requiring a separate returns table.

---

## 4. Multi-Level Validation Gates

The validation suite cleanly separates **Mandatory Hard Gates** from **Advisory Benchmarking**:

| Level | Description | Type | Target |
| :--- | :--- | :--- | :--- |
| **Level 1** | Schema, column presence, data types, primary key uniqueness | Hard Gate | 100% Pass |
| **Level 2** | Referential integrity, zero orphan foreign keys | Hard Gate | 100% Pass (0 orphans) |
| **Level 3** | Business rules, price reconciliation, inventory conservation, return/refund consistency | Hard Gate | 100% Pass |
| **Level 4-7** | Statistical moments, festival seasonality lift, marketing funnel | Advisory | Metric reporting |

---

## 5. Documentation Suite

- [docs/schema.md](docs/schema.md): Complete data dictionary for all 8 tables.
- [docs/assumptions.md](docs/assumptions.md): Comprehensive assumption register.
- [docs/business_rules.md](docs/business_rules.md): Formal definitions of business rules and invariants.
- [docs/generation_method.md](docs/generation_method.md): Mathematical formulations and simulation logic.
- [docs/dataset_card.md](docs/dataset_card.md): Dataset card, intended use, limitations, and ethical considerations.

---

## 6. Reproducibility & Versioning

The generator is fully deterministic. Executing `python generate_dataset.py --seed <SEED>` with identical parameters reproduces the identical dataset down to the floating-point values.
- `v0.1.0-prototype`: 100 customers, 50 products, 1,000 orders (Validated prototype).
- `v1.0.0`: Configured target full dataset for InsightDI downstream ingestion.
# InsightDI_Synthetic_Dataset_Generation
