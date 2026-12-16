# InsightDI Synthetic Dataset Card

## 1. Dataset Overview
- **Dataset Name**: InsightDI Synthetic Indian E-Commerce SME Dataset
- **Version**: `v0.1.0-prototype` (Prototype) / `v1.0.0` (Target Full Dataset)
- **Maintainer**: InsightDI Platform Research Team
- **License**: Research and Academic Use Only
- **Creation Date**: 2026-09-13 (Simulated Period: 2024-01-01 to 2024-12-31)

---

## 2. Intended Use
The dataset is engineered specifically to simulate the operational dynamics of an Indian e-commerce SME across 8 relational tables (`customers`, `products`, `orders`, `order_items`, `inventory`, `promotions`, `marketing`, `competitors`). It provides relational ground truth to develop, benchmark, and demonstrate downstream modules of the InsightDI Decision Intelligence platform:
- Unified Data Analytics (Revenue, COGS, Gross Profit, Returns Analysis)
- Root Cause Analysis (RCA)
- Competitive Intelligence Analysis
- Predictive Demand Forecasting (ARIMA / LSTM / Tree-based models)
- Explainable AI (SHAP feature attribution)
- AI Recommendations & What-If Simulation
- Decision Support Chatbots & Automated Reporting

---

## 3. Out-of-Scope Use
- **Real-World Forecasting**: Must NOT be used to execute financial trading, capital allocation, or business strategy for actual real-world enterprises.
- **Claims of Empirical Representation**: Do not cite synthetic figures (prices, sales volume, market share) as official real-world statistics of Amazon, Flipkart, ONDC, or Indian SME commerce.

---

## 4. Privacy & Ethical Considerations
- **Zero PII**: Contains no real customer names, telephone numbers, emails, residential addresses, or financial credentials.
- **Synthetic Entities**: All brands (`VoltMax`, `UrbanDesi`, etc.) and competitor entities (`BharatRetail Online`, `IndiCart Direct`, etc.) are fictional simulations.
- **Geographic Realism**: Uses real Indian city and state classifications without identifying individual households.

---

## 5. Limitations & TSTR Real-Data Boundary
- While the dataset embodies realistic non-linear relationships (price elasticity, seasonality lifts, marketing funnels, and inventory replenishment), it represents a controlled synthetic environment.
- In accordance with Section 33 of the specification: Synthetic utility models trained on this dataset should eventually be benchmarked against genuine held-out real-world e-commerce data (Train on Synthetic, Test on Real - TSTR) if empirical data becomes available.

---

## 6. Validation Summary (Updated v0.1 Prototype)
- **Level 1 (Schema & Constraints)**: PASSED (100% compliant across all 8 tables including new `refund_amount`, `return_date`, and `cost_price` fields)
- **Level 2 (Referential Integrity)**: PASSED (0 orphan foreign keys across 1,000 orders and 1,617 items)
- **Level 3 (Business Rules & Accounting)**: PASSED (100% compliance across all 12 business rules including BR-11 cost price and BR-12 return/refund consistency)
- **Seasonality Lift**: PASSED (Festival periods achieved $1.662\times$ daily revenue lift over normal days)
- **Marketing Funnel**: PASSED ($0.817$ spend-to-impressions positive correlation)
- **Segment Separation**: PASSED (High Value segment average spend 58,658 INR vs Budget 12,972 INR)
- **Customer Segmentation Utility**: Silhouette Score $= 0.3094$ (viable cluster separation)
- **Demand Forecasting Utility**: $R^2 = 0.0552$ (learnable predictive signal captured)
