from typing import Optional
import pandas as pd
import numpy as np
import shap
from sqlalchemy.orm import Session

from app.services.forecast_service import ForecastService
from app.schemas.rca import FeatureImportance, WaterFallContribution, SHAPExplanationResponse
from app.services.rca_metrics import diagnose


class RCAService:
    run_root_cause_analysis = staticmethod(diagnose)


class TreeSHAPService:
    @staticmethod
    def explain_xgboost_forecast(
        db: Session,
        target_date: Optional[str] = None,
    ) -> SHAPExplanationResponse:
        """
        Use TreeSHAP to explain XGBoost revenue forecast predictions.
        Computes exact game-theoretic Shapley feature attributions (TreeExplainer)
        across features: [day_of_week, month, is_weekend, is_festival, spend].
        """
        models, _, df_daily = ForecastService.train_and_evaluate_models(db)
        xgb_model = models.get("xgboost")
        if xgb_model is None:
            raise RuntimeError("XGBoost model training failed; cannot compute SHAP attributions.")

        feature_cols = ["day_of_week", "month", "is_weekend", "is_festival", "spend"]
        X = df_daily[feature_cols]

        explainer = shap.TreeExplainer(xgb_model)
        shap_values = explainer.shap_values(X)
        expected_val = float(explainer.expected_value)

        mean_abs = np.abs(shap_values).mean(axis=0)
        feature_mean_map = dict(zip(feature_cols, mean_abs))
        sorted_features = sorted(feature_mean_map.items(), key=lambda x: x[1], reverse=True)

        feature_descriptions = {
            "spend": "Marketing Ad Spend (Customer Traffic Acquisition)",
            "is_festival": "Festival Season Promotional Demand Surge",
            "day_of_week": "Weekly Cyclical Pattern (Weekend Shopping Lift)",
            "is_weekend": "Weekend Consumer Discretionary Leisure Buying",
            "month": "Macro Monthly Seasonality & Salary Cycle",
        }

        global_importances: List[FeatureImportance] = []
        for rank, (feat, val) in enumerate(sorted_features, 1):
            feat_idx = feature_cols.index(feat)
            avg_dir = "positive" if shap_values[:, feat_idx].mean() >= 0 else "negative"
            global_importances.append(FeatureImportance(
                feature=feat,
                mean_abs_shap=round(float(val), 2),
                direction_impact=avg_dir,
                rank=rank,
                business_meaning=feature_descriptions.get(feat, feat),
            ))

        if target_date:
            matched = df_daily[df_daily["order_date"].astype(str).str.startswith(target_date)].index
            if not len(matched):
                raise ValueError("No model data for that date.")
            row_idx = df_daily.index.get_loc(matched[0])
        else:
            row_idx = -1
            target_date = str(df_daily["order_date"].iloc[row_idx])[:10]

        target_row = X.iloc[row_idx]
        target_shap = shap_values[row_idx]
        pred_val = float(xgb_model.predict(pd.DataFrame([target_row]))[0])

        waterfall_list: List[WaterFallContribution] = []
        for feat, feat_val, s_val in zip(feature_cols, target_row.values, target_shap):
            s_float = float(s_val)
            impact_type = "increases_prediction" if s_float >= 0 else "decreases_prediction"
            sign = "+" if s_float >= 0 else "-"
            waterfall_list.append(WaterFallContribution(
                feature=feat,
                feature_value=round(float(feat_val), 2),
                shap_value=round(s_float, 2),
                impact_type=impact_type,
                description=f"{feature_descriptions.get(feat, feat)} {sign}₹{abs(s_float):,.2f} impact relative to baseline.",
            ))

        waterfall_list.sort(key=lambda x: abs(x.shap_value), reverse=True)
        top_driver = waterfall_list[0]
        summary = (
            f"Expected baseline daily revenue across historical periods is ₹{expected_val:,.2f}. "
            f"For {target_date}, model predicted ₹{pred_val:,.2f}. "
            f"The primary explanatory feature is '{top_driver.feature}' which {top_driver.impact_type.replace('_', ' ')} "
            f"by ₹{abs(top_driver.shap_value):,.2f}."
        )

        return SHAPExplanationResponse(
            model_name="XGBoost Regressor (TreeSHAP)",
            base_value=round(expected_val, 2),
            prediction_value=round(pred_val, 2),
            target_date=target_date,
            global_feature_importances=global_importances,
            waterfall_contributions=waterfall_list,
            natural_language_xai_summary=summary,
        )
