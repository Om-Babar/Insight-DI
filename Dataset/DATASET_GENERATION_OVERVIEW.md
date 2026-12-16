# InsightDI Synthetic Dataset: Complete Generation Process & Guide

A simple, concise, and easy-to-understand summary of how the **InsightDI Synthetic Indian E-Commerce Dataset** was designed, generated, validated, and benchmarked.

---

## 1. What is This Dataset?

- **Project:** InsightDI (An AI-Powered Decision Intelligence Platform for E-Commerce SMEs).
- **Goal:** To create a realistic, reproducible, and relationally consistent synthetic dataset simulating one full year (2024) of an Indian e-commerce SME.
- **Final Scale:** 
  - **5,000 Customers** | **500 Products** | **100,000 Orders** | **159,770 Order Items**
  - **183,000 Inventory Records** | **124,500 Competitor Observations** | **1,830 Marketing Records** | **9 Festival Promotions**
  - **Currency:** Indian Rupee (₹ INR)
  - **Version:** `v1.0.0` (Seed: `42`)

---

## 2. The 8-Table Relational Schema

Rather than one giant flat CSV or disconnected files, the data is split into 8 clean, normalized relational tables:

```
 customers (5,000) ──────┐
                         ▼
 promotions (9) ────► orders (100,000) ◄──── order_items (159,770) ◄──── products (500)
                         │                                                    ▲
 marketing (1,830) ──────┘                                                    │
                                                                       ┌──────┴──────┐
                                                                       ▼             ▼
                                                                  inventory      competitors
                                                                  (183,000)       (124,500)
```

1. **`customers.csv`**: Demographics (Indian Tier-1/2/3 cities & states), age groups, gender, customer segments, loyalty tiers, payment preferences. *(Zero PII — No real names, emails, or phone numbers)*.
2. **`products.csv`**: SKUs across 8 categories (Electronics, Fashion, Grocery, etc.), cost price, selling price, reorder level, stock, and ratings.
3. **`orders.csv`**: Transactions, channels, payment methods, promotional attribution, order totals, **`refund_amount`**, and **`return_date`**.
4. **`order_items.csv`**: Line items, quantities, unit prices, **`cost_price`** (historical unit cost), discount percentage, and final net price.
5. **`inventory.csv`**: Day-by-day physical stock movement (`opening + restock - sold = closing`), and stockout flags.
6. **`promotions.csv`**: Verified 2024 Indian festival calendar sales (Diwali, Republic Day, Independence Day, etc.).
7. **`marketing.csv`**: Daily digital ad spend across 5 channels (Search, Social, Email, Display, Affiliate) and funnel metrics (Impressions, Clicks, Conversions).
8. **`competitors.csv`**: Market intelligence observations tracking competitor pricing, discounts, ratings, and stock availability over time.

---

## 3. The End-to-End Generation Flow

We followed a disciplined engineering pipeline:

```
┌──────────────┐
│  1. DEFINE   │ Set parameters, date ranges (2024 leap year), seed (42), and business rules.
└──────┬───────┘
       ▼
┌──────────────┐
│  2. DESIGN   │ Build catalog, Indian festival calendar, competitor models, and marketing funnels.
└──────┬───────┘
       ▼
┌──────────────┐
│3. DEMAND ENG │ Calculate daily product demand using price elasticity, seasonality, and ad spend.
└──────┬───────┘
       ▼
┌──────────────┐
│ 4. PROTOTYPE │ Generate small prototype (100 cust / 50 prod / 1,000 orders) in output/prototype/.
└──────┬───────┘
       ▼
┌──────────────┐
│ 5. VALIDATE  │ Run 12 Hard Business Rules + 6 Foreign Key relationships. Fix bugs in code.
└──────┬───────┘
       ▼
┌──────────────┐
│  6. SCALE    │ Generate final dataset (5,000 cust / 500 prod / 100,000 orders) in output/final/.
└──────┬───────┘
       ▼
┌──────────────┐
│7. ML & AUDIT │ Run downstream ML benchmarks (RF, XGBoost, ARIMA, K-Means) + Bias Audit.
└──────────────┘
```

---

## 4. Key Techniques Used in Generation

Instead of using random numbers (`random.randint`), we used real-world mathematical and economic principles:

1. **Central Demand Simulation Engine (`demand_engine.py`)**:
   Demand is driven by a multi-factor formula:
   $$\text{Demand} = \text{BaseDemand} \times \text{Seasonality} \times \text{Promotion} \times \text{Competitor Elasticity} \times \text{Marketing Lift} \times \text{Customer Propensity} + \text{Noise}$$

2. **Microeconomic Price Elasticity**:
   - Compares our net price with competitor prices: $\text{Ratio} = \frac{P_{\text{our}}}{P_{\text{comp}}}$.
   - If our price is lower than the competitor's, demand increases via an elasticity power function: $(\text{Ratio})^{\epsilon}$. If higher, demand decreases.

3. **Indian Festival Calendar Integration (2024)**:
   - Uses real gazetted 2024 dates: Republic Day (Jan 26), Holi (Mar 25), Independence Day (Aug 15), Raksha Bandhan (Aug 19), Navratri (Oct 3–12), Diwali (Nov 1).
   - Generates realistic sales surges ($1.30\times - 2.20\times$) around these festivals.

4. **Marketing Funnel Awareness (Not Direct Orders)**:
   - Spend $\to$ Impressions (CPM) $\to$ Clicks (CTR) $\to$ Conversions (CR).
   - Marketing ad spend creates a daily awareness/traffic lift factor. Marketing conversions represent attribution touchpoints, not direct 1:1 order duplication.

5. **Physical Inventory Conservation**:
   - Stock strictly follows physical warehouse accounting:
     $$\text{Closing Stock} = \text{Opening Stock} + \text{Restocked Units} - \text{Units Sold}$$
   - Units sold match actual customer order items on that day. Stock balances never drop below zero.

6. **Order Returns and Historical Cost Accounting**:
   - Returned orders record an actual refund amount ($> 0$) and a realistic return date (2–14 days later).
   - Order line items record the historical `cost_price` at the exact time of purchase, allowing accurate gross profit calculations:
     $$\text{Gross Profit} = (\text{final\_price} \times \text{quantity}) - (\text{cost\_price} \times \text{quantity})$$

---

## 5. Multi-Level Validation Strategy

Validation separates **Mandatory Hard Gates** (100% Pass required) from **Advisory Metrics**:

### Mandatory Hard Gates (Must have ZERO violations):
- **Level 1 (Schema & Types)**: All columns exist, correct data types, primary keys are 100% unique.
- **Level 2 (Referential Integrity)**: Checked **754,190 foreign keys** across 6 relationships $\to$ **0 orphan keys**.
- **Level 3 (Business Rules BR-01 to BR-12)**:
  - `BR-01`: Registration date $\le$ first order date (0 violations).
  - `BR-03`: `final_price == round(unit_price * (1 - discount_pct / 100), 2)` (0 violations).
  - `BR-04`: `order.total_amount == sum(final_price * quantity)` (0 violations).
  - `BR-05 & BR-06`: Inventory balance reconciles strictly and stock $\ge 0$ (0 violations).
  - `BR-07`: `stockout_flag == (closing_stock == 0)` (0 violations).
  - `BR-08`: `cost_price > 0`, `selling_price >= cost_price` (0 violations).
  - `BR-09`: Promotion active on order date (0 violations).
  - `BR-10`: Discounts bounded within $0 - 70\%$ (0 violations).
  - `BR-11`: Item historical `cost_price > 0` (0 violations).
  - `BR-12`: Returned orders have `refund > 0` and `return_date >= order_date`; non-returned have `refund = 0` and null date (0 violations).

---

## 6. Machine Learning Utility & Downstream Support

To prove the synthetic data is useful for AI, we trained standard ML models on the generated data:

### A. Daily Revenue Forecasting (74-Day Holdout Test)
- **XGBoost Regressor**: **$R^2 = 0.5323$**, $\text{MAE} = 233,290 \text{ INR}$ (18.7% relative error).
- **Random Forest Regressor**: **$R^2 = 0.5076$**, $\text{MAE} = 232,698 \text{ INR}$ (18.6% relative error).
- **Key Feature Importances**: Festival indicator (37.6%), Month/Seasonality (31.2%), Ad spend (17.1%), Day of week (10.4%).
- **Deep Learning Note**: Documented that 1 year of daily data (366 days) is optimal for tree ensembles and ARIMA, but limits deep LSTM models which require multi-year historical sequences.

### B. Customer Behavioral Segmentation
- **K-Means Clustering ($k = 4$)**:
  - Evaluated on 5,000 customers using RFM (Recency, Frequency, Monetary) + Average Order Value.
  - **Silhouette Score: 0.3618** (Confirms distinct, viable customer behavioral personas).

### C. What InsightDI Modules This Data Supports
1. **Unified Data Analytics**: Revenue, order volumes, gross margin, return rates, payment splits.
2. **Root Cause Analysis (RCA)**: Pinpointing why sales dipped (stockouts, competitor price drops, or marketing pauses).
3. **Competitive Intelligence**: Tracking price position vs competitors and elasticity impact.
4. **Predictive Forecasting**: Daily and category-level demand forecasts.
5. **Explainable AI (SHAP)**: Identifying feature attributions behind demand surges.
6. **What-If Simulation**: Simulating the effect of a 10% price discount or a 20% marketing budget increase.

---

## 7. Demographic & Representation Bias Audit

The dataset includes a dedicated audit (`bias_audit.json` / `docs/bias_audit.md`):
- **Geography**: 19 States and 33 Cities across Tier-1 (50%), Tier-2 (35%), and Tier-3 (15%) urban areas.
- **Age Distribution**: 70.56% of shoppers are aged 18–34 (models digital-native e-commerce shoppers).
- **Payment Split**: UPI (46.89%), Cards (20.16%), Cash on Delivery (17.32%), Net Banking (8.13%), Wallets (7.50%).
- **Transparent Disclaimer**: Explicitly declares that this dataset is a simulation of urban/semi-urban e-commerce and does not pretend to be a bias-free census of India.

---

## 8. Summary of Final Output Files

- **`output/prototype/`**: The small prototype (100 customers, 50 products, 1,000 orders) — preserved untouched.
- **`output/final/`**: The complete production dataset:
  - `customers.csv` (5,000 rows)
  - `products.csv` (500 rows)
  - `orders.csv` (100,000 rows)
  - `order_items.csv` (159,770 rows)
  - `inventory.csv` (183,000 rows)
  - `promotions.csv` (9 rows)
  - `marketing.csv` (1,830 rows)
  - `competitors.csv` (124,500 rows)
  - `dataset_metadata.json`, `final_generation_config.json`, `validation_report.json`, `statistical_report.json`, `bias_audit.json`, `utility_report.json`
- **`docs/`**: Full documentation suite (`schema.md`, `assumptions.md`, `business_rules.md`, `generation_method.md`, `dataset_card.md`, `validation_report.md`, `bias_audit.md`, `utility_benchmark_report.md`).
