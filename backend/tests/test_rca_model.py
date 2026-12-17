import numpy as np
import pandas as pd
import pytest
import xgboost as xgb
from app.services.rca_model import train


def test_holdout_does_not_change_model():
    df = pd.DataFrame({"units":np.arange(150)%19+1}, index=pd.date_range("2024-01-01", periods=150))
    df["revenue"] = df.units*500
    model, report = train(df)
    assert report["test"] == 30
    assert report["max_shap_error"] < 0.1
    df.loc[df.index[-30:], "revenue"] *= 10
    changed, other = train(df)
    assert other["xgboost"]["mae"] > report["xgboost"]["mae"]
    x = xgb.DMatrix(df[["units"]])
    np.testing.assert_array_equal(model.predict(x),changed.predict(x))
    with pytest.raises(ValueError):
        train(df.drop(df.index[50]))


def test_scenario_dates_and_split():
    frame = pd.DataFrame({"units":np.arange(150)%19+1},index=pd.date_range("2024-01-01", periods=150))
    frame["revenue"] = frame.units*500
    with pytest.raises(ValueError):
        train(frame,frame)
    older = frame.copy()
    older.index = older.index - pd.Timedelta(days=365)
    _, report = train(frame,older)
    assert report["extra_days"] == 150
    assert report["test_start"] == str(frame.index[120].date())
    assert report["trials"] == 12
