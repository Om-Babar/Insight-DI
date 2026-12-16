# InsightDI Downstream ML Utility Benchmarking Report (v1.0.0)

**Dataset Analyzed:** `output/final/` (5,000 Customers, 500 Products, 100,000 Orders, 366 Days)  
**Evaluation Scope:** Downstream analytical utility for Predictive Forecasting and Behavioral Clustering  

---

## 1. Daily Sales Revenue Forecasting Benchmark

### Task Description
Predict daily total revenue ($y_t$) for an Indian e-commerce SME using chronological temporal, seasonal, and marketing features:
- Day of week (0 to 6)
- Month (1 to 12)
- Weekend indicator
- Verified festival active indicator
- Total daily marketing ad spend (INR)

### Dataset Split
- **Total Days**: 366 (Full year 2024 leap year)
- **Train Horizon**: 292 days (80%, Jan 1, 2024 to Oct 18, 2024)
- **Holdout Test Horizon**: 74 days (20%, Oct 19, 2024 to Dec 31, 2024 - encompasses Diwali & Year-End peak festive seasons)
- **Mean Daily Test Revenue**: **1,245,479.15 INR**

### Comparative Model Performance

| Model | $R^2$ Score | Mean Absolute Error (MAE) | Root Mean Squared Error (RMSE) | Relative MAE Error |
| :--- | :--- | :--- | :--- | :--- |
| **XGBoost Regressor** | **0.5323** | **233,290.82 INR** | **382,590.19 INR** | **18.7%** |
| **Random Forest Regressor**| **0.5076** | **232,698.77 INR** | **392,562.84 INR** | **18.6%** |
| **Classical ARIMA (1,1,1)**| **-0.0837** | **351,375.24 INR** | **582,352.43 INR** | **28.2%** |

### Feature Importance Breakdown (Random Forest)
1. **`is_festival`**: **37.61%** (Primary driver of daily revenue surges)
2. **`month`**: **31.18%** (Q4 festive shopping quarter effect)
3. **`spend`**: **17.10%** (Marketing ad campaign awareness lift)
4. **`day_of_week`**: **10.44%** (Weekend vs mid-week shopping habits)
5. **`is_weekend`**: **3.68%**

### Analysis of Results
- **Ensemble Tree Models (XGBoost & Random Forest)** achieve strong predictive fit ($R^2 > 0.50$, error under $19\%$), demonstrating that the synthetic dataset contains rich, learnable non-linear demand signals connecting festival campaigns, marketing budgets, and calendar seasonality.
- **Univariate ARIMA** struggles on the holdout festive period because it lacks exogenous promotional and marketing covariates.

> [!IMPORTANT]
> **Data Limitation Note Regarding LSTM & Deep Sequence Models**:  
> With a single calendar year of daily observations (366 time steps), deep recurrent models such as LSTM require substantially longer sequence histories (typically 3–5 annual cycles) to generalize long-term seasonal periodicity without severe overfitting. For a 1-year SME dataset, feature-augmented gradient-boosted trees and causal time-series models provide superior stability and explainability (via SHAP).

---

## 2. Customer Behavioral Segmentation Benchmark (K-Means)

### Task Description
Segment 5,000 customers into distinct behavioral personas using RFM (Recency, Frequency, Monetary) and Average Order Value (AOV) features:
- Recency (days since last order)
- Purchase Frequency (order count across 2024)
- Total Monetary Spend (INR)
- Average Order Value (AOV in INR)

### Evaluation Metrics ($k = 4$ Clusters)
- **Evaluated Customers**: 5,000
- **Silhouette Score**: **0.3618**
- **Cluster Inertia**: **5,840.81**
- **Clustering Viability**: **VIABLE (Well-separated, interpretable behavioral tiers)**

### Identified Cluster Profiles
1. **High-Value Champions**: High frequency, highest monetary contribution, multi-item baskets.
2. **Loyal Regulars**: Steady repeat purchases throughout the year, moderate basket sizes.
3. **Festival & Promo Shoppers**: Moderate frequency, highly concentrated around Diwali and discount sales.
4. **Occasional / Churned**: Single-purchase or low-frequency customers with higher recency intervals.

---

## 3. Conclusion

The synthetic dataset successfully provides viable downstream analytical utility for both time-series revenue forecasting and unsupervised customer segmentation, validating its readiness for the InsightDI Decision Intelligence platform.
