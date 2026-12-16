"""Predictive utility benchmarking for InsightDI: Multi-Model Daily Sales Forecasting.

Evaluates:
- Random Forest Regressor
- XGBoost Regressor
- Classical ARIMA (Autoregressive Integrated Moving Average)
Documents the explicit data limitation: one year of daily data limits strong LSTM conclusions.
"""

from typing import Dict, Any
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
import xgboost as xgb
from statsmodels.tsa.arima.model import ARIMA
import warnings


def benchmark_forecasting_utility(datasets: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """Train and compare forecasting models on daily aggregate sales.
    
    Returns:
        Dict with comparative performance metrics across RF, XGBoost, and ARIMA.
    """
    orders_df = datasets["orders"]
    marketing_df = datasets["marketing"]
    promotions_df = datasets["promotions"]
    
    # 1. Aggregate daily orders metrics
    daily_orders = orders_df.groupby("order_date").agg({
        "order_id": "count",
        "total_amount": "sum"
    }).reset_index().rename(columns={"order_id": "order_count", "total_amount": "daily_revenue"})
    
    # Aggregate daily marketing spend
    daily_mkt = marketing_df.groupby("date")["spend"].sum().reset_index().rename(columns={"date": "order_date"})
    
    merged = daily_orders.merge(daily_mkt, on="order_date", how="left").fillna(0)
    merged["order_date_dt"] = pd.to_datetime(merged["order_date"])
    merged["day_of_week"] = merged["order_date_dt"].dt.dayofweek
    merged["month"] = merged["order_date_dt"].dt.month
    merged["is_weekend"] = merged["day_of_week"].isin([5, 6]).astype(int)
    
    # Check festival flag
    fest_ranges = list(zip(promotions_df["start_date"], promotions_df["end_date"]))
    def is_fest(d_str):
        return int(any(s <= d_str <= e for s, e in fest_ranges))
    merged["is_festival"] = merged["order_date"].apply(is_fest)
    
    # Sort chronologically
    merged = merged.sort_values("order_date").reset_index(drop=True)
    
    if len(merged) < 30:
        return {
            "status": "SKIPPED",
            "message": "Insufficient daily records for time-series evaluation."
        }
        
    feature_cols = ["day_of_week", "month", "is_weekend", "is_festival", "spend"]
    X = merged[feature_cols]
    y = merged["daily_revenue"]
    
    # Chronological Train / Test split (80% train, 20% holdout test)
    split_idx = int(len(merged) * 0.8)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
    
    # 1. Random Forest
    rf = RandomForestRegressor(n_estimators=100, random_state=42, max_depth=6)
    rf.fit(X_train, y_train)
    y_pred_rf = rf.predict(X_test)
    rf_r2 = float(r2_score(y_test, y_pred_rf))
    rf_mae = float(mean_absolute_error(y_test, y_pred_rf))
    rf_rmse = float(root_mean_squared_error(y_test, y_pred_rf))
    rf_importances = {col: round(float(imp), 4) for col, imp in zip(feature_cols, rf.feature_importances_)}
    
    # 2. XGBoost Regressor
    xgb_model = xgb.XGBRegressor(
        n_estimators=100,
        max_depth=4,
        learning_rate=0.08,
        random_state=42,
        objective="reg:squarederror"
    )
    xgb_model.fit(X_train, y_train)
    y_pred_xgb = xgb_model.predict(X_test)
    xgb_r2 = float(r2_score(y_test, y_pred_xgb))
    xgb_mae = float(mean_absolute_error(y_test, y_pred_xgb))
    xgb_rmse = float(root_mean_squared_error(y_test, y_pred_xgb))
    
    # 3. Classical ARIMA (1, 1, 1) on univariate daily revenue
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            arima_model = ARIMA(y_train, order=(1, 1, 1))
            arima_fit = arima_model.fit()
            y_pred_arima = arima_fit.forecast(steps=len(y_test))
            arima_r2 = float(r2_score(y_test, y_pred_arima))
            arima_mae = float(mean_absolute_error(y_test, y_pred_arima))
            arima_rmse = float(root_mean_squared_error(y_test, y_pred_arima))
            arima_success = True
        except Exception:
            arima_success = False
            arima_r2, arima_mae, arima_rmse = 0.0, 0.0, 0.0
            
    mean_test_rev = round(float(y_test.mean()), 2)
    
    return {
        "status": "COMPLETED",
        "task": "Daily Revenue Forecasting Benchmarks",
        "horizon_days": len(y_test),
        "mean_test_daily_revenue": mean_test_rev,
        "models": {
            "Random_Forest": {
                "r2_score": round(rf_r2, 4),
                "mae": round(rf_mae, 2),
                "rmse": round(rf_rmse, 2),
                "feature_importances": rf_importances,
            },
            "XGBoost": {
                "r2_score": round(xgb_r2, 4),
                "mae": round(xgb_mae, 2),
                "rmse": round(xgb_rmse, 2),
            },
            "ARIMA_1_1_1": {
                "fitted": arima_success,
                "r2_score": round(arima_r2, 4) if arima_success else None,
                "mae": round(arima_mae, 2) if arima_success else None,
                "rmse": round(arima_rmse, 2) if arima_success else None,
            },
        },
        "learnable_signal": bool(max(rf_r2, xgb_r2) > 0.05),
        "lstm_limitations_note": (
            "With a single calendar year of daily observations (366 steps), deep recurrent models "
            "like LSTM require substantial sequence length and multiple annual cycles to reliably learn "
            "long-term seasonal periodicity without severe overfitting. For 1-year SME datasets, "
            "tree-based ensembles (Random Forest, XGBoost) and ARIMA provide superior stability."
        )
    }
