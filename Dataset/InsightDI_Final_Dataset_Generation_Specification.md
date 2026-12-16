# InsightDI --- Final Synthetic Dataset Generation Specification

## Project

**Project Name:** InsightDI\
**Project Type:** AI-Powered Decision Intelligence Platform for
E-Commerce SMEs\
**Dataset:** Synthetic Indian E-Commerce SME Dataset\
**Purpose:** Final dataset generation, validation, benchmarking,
documentation and reproducible implementation

------------------------------------------------------------------------

# 0. IMPORTANT INSTRUCTIONS FOR THE AI CODING AGENT

You are working on the **InsightDI synthetic dataset generation
module**.

Your job is to design and implement a **high-quality, realistic,
reproducible synthetic Indian e-commerce SME dataset**.

Do not simply generate random CSV rows.

The dataset must contain meaningful relationships between customers,
products, orders, pricing, promotions, inventory, marketing and
competitors so that it can later support:

-   Unified Data Analytics
-   Root Cause Analysis
-   Competitive Intelligence
-   Predictive Forecasting
-   Explainable AI
-   AI Recommendations
-   What-If Simulation
-   AI Chatbot & Reports

## Non-negotiable principles

1.  Do not hallucinate real-world statistics, sources, papers, datasets
    or business facts.
2.  Do not claim that synthetic values are real Indian e-commerce
    statistics.
3.  If a parameter is not supported by a verified source, treat it
    explicitly as an **assumption** and document it.
4.  Do not generate the final dataset directly using an LLM.
5.  The LLM/agent should write, review and improve the generator code.
6.  Python must perform the actual data generation.
7.  Use deterministic random seeds so the dataset is reproducible.
8.  Generate relationally consistent data.
9.  Enforce business rules during generation and validate them after
    generation.
10. Do not allow impossible values merely because random generation
    produced them.
11. Do not silently invent additional technologies or architecture
    components.
12. Keep the implementation understandable enough for a final-year B.E.
    IT project and viva.
13. Prefer a clean, modular Python implementation over an unnecessarily
    complex architecture.
14. Do not add MongoDB, Redis, Kafka, RabbitMQ, Kubernetes, Spark,
    LangChain, LangGraph, Prophet, Chart.js, microservices or API
    Gateway.
15. PostgreSQL is the project's only database. The generated files
    should be compatible with later PostgreSQL ingestion.
16. Do not make all relationships perfectly deterministic. Realistic
    synthetic data should contain variation and noise.
17. Do not make every variable independently random. Important business
    relationships must be represented.
18. Do not use arbitrary formulas without documenting why they exist.
19. Every major assumption must be recorded in `assumptions.md`.
20. Do not call the dataset "realistic" until validation and
    benchmarking provide evidence for that claim.

------------------------------------------------------------------------

# 1. OVERALL GENERATION FLOW

Implement the following end-to-end pipeline:

``` text
DEFINE
  ↓
DESIGN
  ↓
REFERENCE EVIDENCE + ASSUMPTIONS
  ↓
BUSINESS RULES
  ↓
PYTHON GENERATOR
  ↓
SMALL PROTOTYPE DATASET
  ↓
VALIDATION
  ↓
FIX GENERATOR
  ↓
FULL DATASET GENERATION
  ↓
STATISTICAL / DOMAIN / RELATIONAL VALIDATION
  ↓
UTILITY BENCHMARKING
  ↓
OPTIONAL SYNTHETIC-DATA MODEL EXPERIMENTS
  ↓
COMPARE RESULTS
  ↓
FINAL DATASET
  ↓
DOCUMENTATION
```

Do not skip directly to large-scale generation.

------------------------------------------------------------------------

# 2. DATASET OBJECTIVE

Generate a synthetic dataset representing an **Indian e-commerce SME**.

The dataset should simulate:

-   Customers
-   Products
-   Orders
-   Product-level order items
-   Inventory movement
-   Promotions
-   Marketing activity
-   Competitor observations
-   Pricing and discounts
-   Customer behaviour
-   Seasonal demand
-   Product performance

The dataset should be useful for analytics and AI/ML experiments.

The dataset should not pretend to represent any particular real company.

------------------------------------------------------------------------

# 3. INITIAL DATASET SCOPE

Use configurable parameters instead of hard-coding values throughout the
code.

Create a central configuration file.

Initial development target:

``` text
Customers: configurable
Products: configurable
Orders: configurable
Time period: configurable
```

Start development with a **small prototype**, for example:

``` text
100 customers
50 products
1,000 orders
```

After validation passes, scale to the final target size.

The exact final size must be configurable and documented.

Do not generate millions of rows unless there is a demonstrated need.

------------------------------------------------------------------------

# 4. TIME PERIOD

Use a configurable historical period.

Recommended development approach:

``` text
Prototype:
1 year

Final:
1 year initially
```

The system should support changing the start and end dates through
configuration.

Use daily timestamps/dates where appropriate.

The data must preserve temporal relationships.

Examples:

-   Orders occur on valid dates.
-   Promotions occur within valid date ranges.
-   Inventory changes over time.
-   Marketing activity occurs on valid dates.
-   Competitor observations are time-dependent.
-   Seasonality is represented through time.

------------------------------------------------------------------------

# 5. FINAL RELATIONAL SCHEMA

Create separate relational datasets.

Minimum required tables:

``` text
customers
products
orders
order_items
inventory
promotions
marketing
competitors
```

Optional tables may be proposed only if clearly justified and necessary.

Do not add unnecessary tables merely to make the architecture look
larger.

------------------------------------------------------------------------

# 6. CUSTOMERS TABLE

## Required columns

``` text
customer_id
age_group
gender
city
state
customer_segment
loyalty_status
preferred_payment_method
registration_date
```

## Requirements

-   `customer_id` must be unique.
-   Customer locations should use Indian cities/states.
-   Avoid using personal identifiable information.
-   Do not generate real people's names, phone numbers, emails or
    addresses.
-   `age_group` should use predefined categories.
-   `customer_segment` should support later segmentation.
-   `loyalty_status` should affect purchasing behaviour
    probabilistically.
-   Payment method should be realistic but must be treated as a
    configurable assumption unless supported by evidence.
-   Registration date must occur on or before the customer's first
    order.

Possible payment categories:

``` text
UPI
Card
Cash on Delivery
Net Banking
Wallet
```

Do not assume these proportions are real-world facts without evidence.

------------------------------------------------------------------------

# 7. PRODUCTS TABLE

## Required columns

``` text
product_id
product_name
category
brand
cost_price
selling_price
current_stock
reorder_level
rating
```

## Requirements

Categories should represent plausible Indian e-commerce categories.

Example configurable categories:

``` text
Electronics
Fashion
Home & Kitchen
Beauty & Personal Care
Grocery
Sports
Books
Accessories
```

These are design categories, not claims about actual market share.

## Business rules

-   `cost_price > 0`
-   `selling_price > 0`
-   Normally `selling_price >= cost_price`, unless a deliberate
    loss-leading scenario is explicitly configured.
-   `rating` must remain within the configured valid range.
-   `current_stock >= 0`
-   `reorder_level >= 0`

Product prices should vary by category.

Do not use the same price distribution for every category.

------------------------------------------------------------------------

# 8. ORDERS TABLE

## Required columns

``` text
order_id
customer_id
order_date
order_status
channel
payment_method
promotion_id
total_amount
```

## Requirements

-   `order_id` must be unique.
-   Every `customer_id` must exist in `customers`.
-   `order_date` must fall within the dataset period.
-   `payment_method` should normally be consistent with the customer's
    preferred payment method probabilistically, while allowing
    variation.
-   `promotion_id` may be null when no promotion is used.
-   `total_amount` must equal the sum of the relevant order-item final
    amounts.
-   Orders should have realistic status values.

Example statuses:

``` text
Delivered
Cancelled
Returned
Pending
```

Keep the status distribution configurable.

------------------------------------------------------------------------

# 9. ORDER_ITEMS TABLE

## Required columns

``` text
order_item_id
order_id
product_id
quantity
unit_price
discount_pct
final_price
```

## Core formula

For each order item:

``` text
final_price =
unit_price * (1 - discount_pct / 100)
```

Order total:

``` text
total_amount =
sum(final_price * quantity)
```

## Rules

-   `quantity > 0`
-   `unit_price > 0`
-   `discount_pct >= 0`
-   `discount_pct` must remain within configured limits.
-   `final_price >= 0`
-   Every `order_id` must exist.
-   Every `product_id` must exist.
-   An order may contain multiple products.
-   Avoid generating duplicate product entries within the same order
    unless intentionally supported.

------------------------------------------------------------------------

# 10. INVENTORY TABLE

## Required columns

``` text
inventory_id
product_id
date
opening_stock
units_sold
restocked_units
closing_stock
stockout_flag
```

## Core relationship

``` text
closing_stock =
opening_stock
+ restocked_units
- units_sold
```

## Rules

-   Inventory cannot become negative.
-   `opening_stock >= 0`
-   `units_sold >= 0`
-   `restocked_units >= 0`
-   `closing_stock >= 0`
-   Inventory should generally decrease when sales increase.
-   Restocking should occur based on configurable reorder logic.
-   Stockouts should be possible for some products.
-   High-demand products should have a greater chance of approaching
    stockout.

Inventory must be generated consistently with order demand rather than
independently.

------------------------------------------------------------------------

# 11. PROMOTIONS TABLE

## Required columns

``` text
promotion_id
promotion_name
start_date
end_date
discount_pct
promotion_type
festival
```

## Requirements

Promotions should represent events such as:

``` text
Festival Sale
Diwali Sale
Independence Day Sale
Republic Day Sale
Seasonal Sale
Clearance Sale
Weekend Sale
```

These are synthetic business events.

Do not claim that the generated promotion names or discount levels
represent actual commercial campaigns.

## Rules

-   `start_date <= end_date`
-   `discount_pct` within configured limits.
-   Orders can reference only promotions active on the order date.
-   Promotional periods should influence demand probabilistically.

------------------------------------------------------------------------

# 12. SEASONALITY

Seasonality is a core requirement.

The generator should support:

``` text
Normal period
Festival period
Holiday period
Promotional period
```

The system should allow configurable demand multipliers.

Conceptually:

``` text
Baseline demand
      ↓
Seasonality factor
      ↓
Promotion factor
      ↓
Price factor
      ↓
Competitor factor
      ↓
Customer behaviour
      ↓
Final demand
```

Do not make every Diwali day identical.

Use a smooth/randomized effect around seasonal periods.

Seasonal effects should be measurable during validation.

------------------------------------------------------------------------

# 13. DEMAND GENERATION

Demand should be generated from multiple factors.

At minimum consider:

``` text
Base product demand
Customer behaviour
Price
Discount
Promotion
Seasonality
Competitor price
Product rating
Inventory availability
Random variation
```

The relationships should be probabilistic.

Example conceptual model:

``` text
Demand =
Base Demand
× Seasonality Effect
× Promotion Effect
× Price Effect
× Competitive Effect
× Customer Effect
+ Random Variation
```

This is a conceptual structure.

The exact mathematical implementation must be documented.

Do not claim that this formula is an established real-world law.

------------------------------------------------------------------------

# 14. CUSTOMER BEHAVIOUR

Different customers should behave differently.

Possible segments:

``` text
Budget / Price Sensitive
Regular
Loyal
Occasional
High Value
```

These are synthetic modelling categories.

Behaviour can influence:

-   Purchase frequency
-   Average order value
-   Discount sensitivity
-   Product category preference
-   Repeat purchases

Do not make segment behaviour completely deterministic.

Example:

``` text
Price-sensitive customer
→ higher probability of purchasing during discounts

Loyal customer
→ higher probability of repeat purchase

High-value customer
→ higher expected spending
```

------------------------------------------------------------------------

# 15. PRICING AND DISCOUNTS

Pricing should vary across products and categories.

Discounts should vary by:

-   Promotion
-   Product
-   Event
-   Date

Important relationship:

``` text
Discount ↑
       ↓
Purchase probability generally ↑
       ↓
Demand generally ↑
```

However, do not force demand to always increase for every individual
transaction.

Include random variation and product/customer differences.

------------------------------------------------------------------------

# 16. COMPETITIVE INTELLIGENCE DATA

Competitive Intelligence is a **core InsightDI feature**.

The competitor table must allow analysis of:

-   Competitor pricing
-   Competitor discounts
-   Competitor ratings
-   Availability
-   Relative market position
-   Market movement

## Required columns

``` text
competitor_id
date
product_id
competitor_name
competitor_price
competitor_discount
competitor_rating
availability
```

## Requirements

Competitor data must be synthetic.

Do not pretend that these observations were scraped from Amazon,
Flipkart or another marketplace.

Do not implement unrestricted scraping.

Use the term:

**E-Commerce Data Acquisition / Connector**

when discussing possible future external data acquisition.

## Competitive relationship

Conceptually:

``` text
Our price
    ↓
Competitor price
    ↓
Relative price position
    ↓
Demand influence
```

Competitor observations should vary over time.

------------------------------------------------------------------------

# 17. MARKETING TABLE

## Required columns

``` text
marketing_id
date
channel
spend
impressions
clicks
conversions
```

Possible channels:

``` text
Search
Social Media
Email
Display
Affiliate
```

These are configurable synthetic channels.

## Relationships

Marketing spend should have a probabilistic relationship with:

``` text
impressions
    ↓
clicks
    ↓
conversions
    ↓
orders
```

Do not make these relationships perfectly linear.

Marketing effects may vary by channel and date.

------------------------------------------------------------------------

# 18. BUSINESS RULE ENGINE

Create a dedicated business-rule module.

Example rules:

``` text
Customer must exist before order.
Product must exist before order item.
Order date must be valid.
Promotion must be active when referenced.
Inventory cannot be negative.
Prices cannot be negative.
Discounts cannot exceed configured limits.
Order total must match order items.
Closing inventory must reconcile with inventory movement.
Registration date <= first order date.
Foreign keys must be valid.
```

Business rules should be reusable and testable.

------------------------------------------------------------------------

# 19. GENERATION ORDER

Generate entities in dependency order.

Use:

``` text
1. Configuration
      ↓
2. Customers
      ↓
3. Products
      ↓
4. Promotions
      ↓
5. Competitor observations
      ↓
6. Marketing activity
      ↓
7. Orders + Order Items
      ↓
8. Inventory
      ↓
9. Derived metrics
```

However, inventory must remain logically connected to order demand.

Do not generate every table independently.

------------------------------------------------------------------------

# 20. DERIVED VALUES

Where possible, derive values instead of independently sampling them.

Examples:

``` text
final_price
total_amount
closing_stock
stockout_flag
```

This prevents contradictions.

Example:

``` text
unit_price = 1000
discount = 20%

final_price = 800
```

Do not independently generate `final_price = 923`.

------------------------------------------------------------------------

# 21. RANDOMNESS AND REPRODUCIBILITY

Use a fixed random seed.

Example:

``` text
SEED = configurable
```

Running the generator with the same configuration and seed should
reproduce the same dataset.

Allow changing the seed for generating alternative synthetic versions.

Document:

-   Seed
-   Dataset size
-   Date range
-   Configuration
-   Generator version

------------------------------------------------------------------------

# 22. TECHNOLOGY REQUIREMENTS

Use a simple Python stack.

Primary tools:

``` text
Python
Pandas
NumPy
```

Use additional packages only when they provide a clear need.

For synthetic-data modelling experiments, SDV may be evaluated later.

Do not introduce unnecessary infrastructure.

------------------------------------------------------------------------

# 23. PROJECT STRUCTURE

Create a clean project structure similar to:

``` text
dataset_generator/
│
├── config/
│   ├── parameters.py
│   ├── categories.py
│   └── business_rules.py
│
├── generators/
│   ├── customers.py
│   ├── products.py
│   ├── promotions.py
│   ├── competitors.py
│   ├── marketing.py
│   ├── orders.py
│   └── inventory.py
│
├── validation/
│   ├── schema_validation.py
│   ├── relational_validation.py
│   ├── business_validation.py
│   └── statistical_validation.py
│
├── benchmarking/
│   └── utility_benchmark.py
│
├── output/
│
├── generate_dataset.py
├── validate_dataset.py
├── benchmark_dataset.py
├── requirements.txt
└── README.md
```

Keep the structure flexible if a simpler structure is technically
better.

Do not create files merely to increase the file count.

------------------------------------------------------------------------

# 24. GENERATION PHASE 1 --- PROTOTYPE

Before final generation:

Generate a small dataset.

Example:

``` text
100 customers
50 products
1,000 orders
```

Then run every validation category.

Do not proceed to the final dataset if the prototype contains major
violations.

------------------------------------------------------------------------

# 25. VALIDATION --- LEVEL 1: SCHEMA

Check:

-   Required columns exist.
-   Correct data types.
-   IDs are unique where required.
-   Dates are valid.
-   Null values are within allowed limits.
-   Categorical values belong to allowed categories.

Produce a machine-readable validation report.

------------------------------------------------------------------------

# 26. VALIDATION --- LEVEL 2: REFERENTIAL INTEGRITY

Check:

``` text
orders.customer_id → customers.customer_id

order_items.order_id → orders.order_id

order_items.product_id → products.product_id

inventory.product_id → products.product_id

competitors.product_id → products.product_id

orders.promotion_id → promotions.promotion_id
```

No orphan foreign keys.

Report:

``` text
total references
valid references
invalid references
```

Target:

``` text
invalid references = 0
```

------------------------------------------------------------------------

# 27. VALIDATION --- LEVEL 3: BUSINESS RULES

Check:

``` text
price >= 0
quantity > 0
discount within range
inventory >= 0
closing_stock >= 0
order total reconciles
inventory reconciliation works
promotion dates are valid
registration date <= first order
```

Generate:

``` text
business_validation_report.json
business_validation_report.csv
```

------------------------------------------------------------------------

# 28. VALIDATION --- LEVEL 4: STATISTICAL FIDELITY

Compare generated distributions against:

1.  Verified reference data, when available.
2.  Explicitly documented target distributions.
3.  Internal consistency expectations.

Do not invent a "real-world benchmark" if none exists.

Evaluate:

-   Mean
-   Median
-   Variance
-   Standard deviation
-   Quantiles
-   Distribution shape
-   Category proportions
-   Correlations
-   Time-series patterns

Potential metrics:

``` text
KS statistic
Chi-square
Jensen-Shannon divergence
Wasserstein distance
```

Use metrics only where appropriate for the variable type.

------------------------------------------------------------------------

# 29. VALIDATION --- LEVEL 5: RELATIONAL FIDELITY

Check distributions such as:

``` text
orders per customer
items per order
sales per product
sales by category
inventory movement
promotion usage
repeat customer behaviour
```

The objective is to ensure relationships between tables are meaningful.

------------------------------------------------------------------------

# 30. VALIDATION --- LEVEL 6: SEASONALITY

Verify that configured seasonal events actually produce measurable
changes.

For example:

``` text
Normal period
vs
Festival period
```

Compare:

-   Order count
-   Units sold
-   Revenue
-   Discount usage
-   Inventory movement

Do not require an exact multiplier unless the generator explicitly
defines one.

------------------------------------------------------------------------

# 31. VALIDATION --- LEVEL 7: BUSINESS RELATIONSHIPS

Check whether intended relationships appear in generated data.

Examples:

``` text
Discount vs demand

Marketing spend vs conversions

Competitor price vs demand

Rating vs product demand

Seasonality vs orders

Customer segment vs spending

Inventory vs sales
```

Use correlation or other suitable analysis carefully.

Remember:

**Correlation in synthetic data does not prove real-world causation.**

------------------------------------------------------------------------

# 32. UTILITY BENCHMARKING

The dataset must eventually demonstrate usefulness for InsightDI.

Possible tasks:

### Forecasting

``` text
Synthetic historical sales
        ↓
ARIMA / LSTM / other selected model
        ↓
Forecast
```

### Predictive modelling

``` text
Synthetic features
        ↓
XGBoost / Random Forest
        ↓
Prediction
```

### Segmentation

``` text
Customer behaviour
        ↓
K-Means
        ↓
Customer segments
```

The goal is to verify that the dataset contains useful analytical
structure.

------------------------------------------------------------------------

# 33. TSTR / REAL-DATA LIMITATION

If genuine real-world Indian SME data is unavailable:

Do not claim:

> "TSTR proved that our synthetic dataset matches real Indian
> e-commerce."

Instead clearly state the limitation.

If an appropriate real reference/test dataset becomes available later,
evaluate:

``` text
Train on Synthetic
        ↓
Test on Real
```

This is preferred because utility is stronger when evaluated against
real held-out data.

------------------------------------------------------------------------

# 34. SYNTHETIC MODEL EXPERIMENTS

Do not begin with complex generative models.

First create:

``` text
Rule-based + statistical baseline
```

Then, if useful and computationally feasible, experiment with:

``` text
Gaussian Copula
CTGAN
TVAE
Diffusion-based tabular model
```

The uploaded methodology recommends a hybrid strategy and comparison of
approaches rather than assuming one model is universally best.

The model must be selected based on measured results, not popularity.

------------------------------------------------------------------------

# 35. MODEL COMPARISON

If multiple synthetic-data models are tested, create a comparison table:

``` text
Method
Fidelity
Utility
Domain Validity
Relational Consistency
Generation Time
Complexity
Notes
```

Do not declare a winner without measurements.

Example conclusion format:

``` text
The final generation method was selected because it
provided the best overall balance of statistical fidelity,
utility and domain consistency for the InsightDI dataset.
```

Only use this conclusion if the benchmark results actually support it.

------------------------------------------------------------------------

# 36. FINAL DATASET QUALITY GATE

The dataset is considered ready only when:

``` text
✓ Schema validation passed
✓ Referential integrity passed
✓ Business-rule validation passed
✓ No impossible values
✓ Derived values reconcile
✓ Seasonal patterns are present
✓ Important relationships are present
✓ Statistical evaluation completed
✓ Utility evaluation completed where possible
✓ Assumptions documented
✓ Generation seed documented
✓ Generator code reproducible
✓ Validation reports generated
✓ Dataset version recorded
```

Do not silently ignore failed checks.

------------------------------------------------------------------------

# 37. FINAL OUTPUT FILES

Generate:

``` text
output/
│
├── customers.csv
├── products.csv
├── orders.csv
├── order_items.csv
├── inventory.csv
├── promotions.csv
├── marketing.csv
├── competitors.csv
│
├── dataset_metadata.json
├── validation_report.json
├── statistical_report.json
├── utility_report.json
└── generation_summary.json
```

Also create documentation:

``` text
README.md
schema.md
assumptions.md
business_rules.md
generation_method.md
validation_report.md
benchmark_report.md
dataset_card.md
```

------------------------------------------------------------------------

# 38. DATASET METADATA

Create metadata containing at least:

``` text
dataset_name
version
generation_date
random_seed
date_range
number_of_customers
number_of_products
number_of_orders
number_of_order_items
number_of_inventory_records
number_of_promotions
number_of_marketing_records
number_of_competitor_records
generator_version
generation_method
assumptions_reference
```

------------------------------------------------------------------------

# 39. DATASET VERSIONING

Use simple versions:

``` text
v0.1 → initial prototype
v0.2 → corrected business rules
v0.3 → validated prototype
v1.0 → final dataset
```

Do not overwrite important previous versions without keeping
reproducibility information.

------------------------------------------------------------------------

# 40. DOCUMENTATION REQUIREMENTS

## README.md

Explain:

-   Dataset purpose
-   Scope
-   Tables
-   Generation method
-   How to run generator
-   How to validate
-   How to reproduce
-   Limitations

## schema.md

Document every table and column.

For each column include:

``` text
Column
Type
Description
Generation method
Business meaning
Constraints
```

## assumptions.md

For every unsupported value/distribution record:

``` text
Parameter
Chosen value/range
Reason
Source if available
Otherwise: explicitly mark as assumption
```

## business_rules.md

Document every important relationship.

## generation_method.md

Explain:

``` text
Rule-based generation
Statistical sampling
Demand generation
Seasonality
Customer behaviour
Inventory logic
Competitive intelligence
Validation
Benchmarking
```

## dataset_card.md

Include:

-   Dataset purpose
-   Synthetic nature
-   Intended use
-   Out-of-scope use
-   Generation method
-   Limitations
-   Privacy considerations
-   Validation results
-   Version

------------------------------------------------------------------------

# 41. PRIVACY

The dataset must be synthetic.

Do not use:

-   Real customer names
-   Real phone numbers
-   Real email addresses
-   Real addresses
-   Personal identifiers

If real reference data is ever used for modelling, ensure the final
synthetic output does not simply reproduce identifiable records.

Do not claim formal differential privacy unless it has actually been
implemented and evaluated.

------------------------------------------------------------------------

# 42. NO FAKE EXTERNAL DATA

Do not generate fake claims such as:

``` text
"According to Amazon..."
"According to Flipkart..."
"According to ONDC..."
```

unless the project has a verified source.

The synthetic competitor table is a simulation.

Label it accordingly.

------------------------------------------------------------------------

# 43. IMPORTANT INSIGHTDI CONNECTION

The final dataset should support this downstream architecture:

``` text
Synthetic E-Commerce Data
          ↓
Data Acquisition / Ingestion
          ↓
Validation + Processing
          ↓
PostgreSQL
          ↓
Unified Data Analytics
          ↓
 ┌────────┼───────────────┐
 ↓        ↓               ↓
RCA   Competitive     Predictive
      Intelligence    Forecasting
 ↓        ↓               ↓
 └────────┼───────────────┘
          ↓
     Explainable AI
        (SHAP)
          ↓
    AI Recommendations
          ↓
     What-If Simulation
          ↓
   AI Chatbot & Reports
          ↓
      Decision Support
```

The dataset should provide the data necessary for these future modules.

------------------------------------------------------------------------

# 44. TECHNOLOGY BOUNDARY

Current InsightDI stack:

``` text
Frontend:
React.js
Tailwind CSS
Recharts

Backend:
Python
FastAPI
Pandas

Database:
PostgreSQL ONLY

Security/API:
JWT
CORS
Exception Handling

AI/ML:
XGBoost
Random Forest
K-Means
ARIMA
LSTM
SHAP/XAI

LLM:
Google Gemini API
OpenAI API

Development:
VS Code
Git
GitHub

Deployment:
Docker
AWS
```

This dataset-generation task primarily uses:

``` text
Python
Pandas
NumPy
```

and potentially:

``` text
SDV
```

for later synthetic-data experiments.

Do not add unrelated infrastructure.

------------------------------------------------------------------------

# 45. IMPLEMENTATION WORKFLOW FOR THE AI AGENT

Work in small stages.

## Stage A --- Inspect

1.  Inspect the existing repository.
2.  Do not overwrite existing project files blindly.
3.  Identify whether a dataset-generation module already exists.
4.  Read existing documentation before creating conflicting structures.

## Stage B --- Plan

Create a concise implementation plan.

Before coding, identify:

-   Files to create
-   Files to modify
-   Configuration parameters
-   Dependencies
-   Generation order
-   Validation strategy

## Stage C --- Implement configuration

Create central configuration for:

-   Dataset size
-   Date range
-   Random seed
-   Categories
-   Customer segments
-   Payment methods
-   Channels
-   Promotion types
-   Price ranges
-   Discount ranges
-   Demand parameters
-   Inventory parameters

Do not scatter magic numbers throughout the code.

## Stage D --- Implement generators

Implement:

``` text
customers
products
promotions
competitors
marketing
orders
order_items
inventory
```

## Stage E --- Implement validation

Implement:

``` text
schema validation
referential validation
business-rule validation
statistical validation
```

## Stage F --- Generate prototype

Generate the small dataset.

Inspect validation results.

## Stage G --- Fix

If validation fails:

``` text
Identify cause
   ↓
Fix generator/rule
   ↓
Regenerate
   ↓
Validate again
```

Do not manually edit the CSV to hide errors.

The generator itself must be corrected.

## Stage H --- Scale

After prototype passes:

Generate the configured final dataset.

## Stage I --- Benchmark

Run statistical and utility evaluation.

## Stage J --- Document

Generate all required documentation and metadata.

------------------------------------------------------------------------

# 46. COMMAND-LINE EXPERIENCE

Prefer a simple interface such as:

``` bash
python generate_dataset.py
```

and:

``` bash
python validate_dataset.py
```

and:

``` bash
python benchmark_dataset.py
```

If useful, support configurable arguments such as:

``` bash
python generate_dataset.py --seed 42
python generate_dataset.py --customers 1000 --products 500 --orders 50000
```

Do not over-engineer the CLI.

------------------------------------------------------------------------

# 47. ERROR HANDLING

The generator should fail clearly when configuration is invalid.

Examples:

``` text
Invalid date range
Negative dataset size
Invalid discount range
Invalid price range
Invalid category configuration
```

Do not silently correct dangerous configuration errors.

------------------------------------------------------------------------

# 48. PERFORMANCE

The generator should be efficient enough for the intended final dataset
size.

Avoid:

-   Unnecessary nested loops over huge datasets
-   Repeated expensive DataFrame operations
-   Excessive memory duplication
-   Generating millions of rows unnecessarily

Optimize only after correctness is established.

Correctness comes first.

------------------------------------------------------------------------

# 49. CODE QUALITY

Use:

-   Clear function names
-   Type hints where useful
-   Docstrings for major functions
-   Modular functions
-   Configuration-driven parameters
-   Reproducible random seeds
-   Meaningful variable names
-   Basic logging

Avoid:

-   One giant Python file
-   Hard-coded magic numbers
-   Hidden business rules
-   Duplicate logic
-   Unexplained formulas

------------------------------------------------------------------------

# 50. WHAT NOT TO DO

Do NOT:

``` text
❌ Ask an LLM to generate the complete CSV directly
❌ Generate every column independently
❌ Use random.randint() for everything
❌ Create fake "real-world" statistics
❌ Invent citations
❌ Claim real-world accuracy without evidence
❌ Make all relationships deterministic
❌ Manually edit invalid output
❌ Add MongoDB
❌ Add unnecessary distributed systems
❌ Add LangChain/LangGraph
❌ Assume unrestricted marketplace scraping
❌ Use an LLM as the numerical forecasting engine
❌ Call Gemini/OpenAI the XAI technique
❌ Claim SHAP is an LLM
```

------------------------------------------------------------------------

# 51. SUCCESS CRITERIA

The final dataset should be:

### Realistic

It should contain plausible distributions and relationships.

### Valid

It should obey all defined schema and business constraints.

### Relationally consistent

Foreign keys and cross-table relationships should work.

### Useful

It should support InsightDI analytics and ML experiments.

### Reproducible

The same configuration and seed should reproduce the dataset.

### Transparent

Every important assumption and generation method should be documented.

### Research-ready

Validation and benchmarking results should be recorded.

------------------------------------------------------------------------

# 52. FINAL AGENT BEHAVIOUR

Do not try to complete everything blindly in one huge step.

Proceed in this order:

``` text
1. Inspect repository
2. Create implementation plan
3. Implement configuration
4. Implement schema
5. Implement customer generator
6. Implement product generator
7. Implement promotion generator
8. Implement competitor generator
9. Implement marketing generator
10. Implement order/order-item generator
11. Implement inventory generator
12. Implement validation
13. Generate small prototype
14. Run validation
15. Fix problems
16. Generate full dataset
17. Run statistical evaluation
18. Run utility evaluation where possible
19. Produce reports
20. Produce final documentation
21. Freeze final dataset version
```

After each major stage, run the relevant code and verify its output.

Do not merely write code and assume it works.

------------------------------------------------------------------------

# 53. FINAL EXPECTED RESULT

At completion, the project should contain:

``` text
A reproducible Python synthetic-data generator
                    +
A relational synthetic Indian e-commerce dataset
                    +
Business rules
                    +
Validation framework
                    +
Statistical evaluation
                    +
Utility benchmarking where possible
                    +
Complete documentation
```

The final dataset is not just a collection of random rows.

It is a **controlled synthetic e-commerce environment** designed
specifically to support the InsightDI Decision Intelligence platform.

------------------------------------------------------------------------

# 54. RESEARCH METHODOLOGY BASIS

The generation methodology follows the project's established framework:

``` text
DEFINE
   ↓
DESIGN
   ↓
GENERATE
   ↓
VALIDATE / BENCHMARK
   ↓
DOCUMENT
```

The methodology emphasizes:

-   Purpose and requirements
-   Schema design
-   Relationships and business rules
-   Real-world evidence where available
-   Rule/statistical generation
-   Learned synthetic-data approaches as experiments
-   Statistical fidelity
-   Utility
-   Privacy/uniqueness
-   Domain consistency
-   Reproducibility

Use this document as the implementation specification.

Do not replace the methodology with unsupported assumptions.

------------------------------------------------------------------------

# 55. START NOW

Begin with **Stage 1: Inspect the repository**.

Then provide a short implementation plan before modifying files.

After that, implement the configuration and schema first.

Do not generate the final dataset until the prototype generator and
validation system are working.

The final objective is not merely to produce data.

The objective is to produce a **validated, reproducible and
research-defensible synthetic dataset for InsightDI**.
