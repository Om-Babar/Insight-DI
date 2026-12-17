"""Offline rolling-origin revenue benchmark. Run with Python 3.12."""
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from lightgbm import LGBMRegressor
from xgboost import XGBRegressor
from statsmodels.tsa.statespace.sarimax import SARIMAX

ROOT = Path(__file__).resolve().parent / 'forecast_offline'
OUT = ROOT / 'benchmark'
HORIZONS = (7, 30, 90)


def load(root=ROOT):
    parts = [pd.read_csv(root / f'{s}.csv', parse_dates=['date'], index_col='date')
             for s in ('train', 'validation', 'test')]
    df = pd.concat(parts)
    assert list(map(len, parts)) == [730, 181, 184]
    assert df.index.equals(pd.date_range('2021-01-01', '2023-12-31'))
    y = df.pop('daily_revenue')
    assert (y > 0).all()
    df['q4'] = (df.month >= 10).astype(int)
    df['early_year'] = (df.month <= 2).astype(int)
    df['midweek'] = df.day_of_week.isin([1, 2]).astype(int)
    df['sale'] = (df.planned_discount_pct > 0).astype(int)
    for row in pd.read_csv(root / 'raw/promotions.csv').itertuples():
        col = 'event_' + row.festival
        if col not in df:
            df[col] = 0
        df.loc[row.start_date:row.end_date, col] = 1
    orders = pd.read_csv(root / 'raw/orders.csv', parse_dates=['order_date'])
    marketing = pd.read_csv(root / 'raw/marketing.csv', parse_dates=['date'])
    history = pd.DataFrame(dict(revenue=y, orders=orders.groupby('order_date').size(),
                                spend=marketing.groupby('date').spend.sum()))
    np.testing.assert_allclose(y, orders.groupby('order_date').total_amount.sum(), atol=.01)
    return y, df, history


def features(calendar, history, horizon):
    # Even the last date of a forecast block can only see the prior block.
    x = calendar.copy()
    past = history.shift(horizon)
    for col in past:
        for days in (7, 28):
            x[f'{col}_mean_{days}'] = past[col].rolling(days).mean()
    x['volatility'] = past.revenue.rolling(28).std()
    x['same_weekday'] = history.revenue.shift(7 * ((horizon + 6) // 7))
    x['trend'] = x.revenue_mean_7 / x.revenue_mean_28
    return x


def candidates():
    return {
        'Ridge': make_pipeline(StandardScaler(), Ridge(alpha=20)),
        'Random Forest': RandomForestRegressor(n_estimators=160, min_samples_leaf=3,
                                                random_state=137, n_jobs=2),
        'XGBoost': XGBRegressor(n_estimators=160, max_depth=3, learning_rate=.045,
                                random_state=137, n_jobs=2),
        'LightGBM': LGBMRegressor(n_estimators=140, num_leaves=9, min_child_samples=5,
                                  learning_rate=.04, random_state=137, n_jobs=2, verbosity=-1)
    }


def evaluate(stage, start, end, y, calendar, history):
    rows = []
    # Fit once per split. Later blocks refresh observed history, never model weights.
    regressors = ['planned_discount_pct','q4','early_year'] + [
        c for c in calendar if c.startswith('event_')]
    frame = calendar[regressors].copy()
    day = (frame.index - pd.Timestamp("2021-01-01")).days.to_numpy()
    for period, count in [(7,3),(365.25,4)]:
        for k in range(1,count+1):
            angle = 2*np.pi*k*day/period
            frame[f'sin_{period}_{k}'] = np.sin(angle)
            frame[f'cos_{period}_{k}'] = np.cos(angle)
    harmonic = Ridge(alpha=1).fit(frame.iloc[:start], np.log(y.iloc[:start]))
    seasonal_pred = np.exp(harmonic.predict(frame.iloc[start:end]))
    def seasonal(n):
        return SARIMAX(np.log(y.iloc[:n].to_numpy()/1e6), order=(1,0,0),
                       seasonal_order=(1,0,0,7), trend='c')
    fitted = seasonal(start).fit(method='powell', maxiter=300, disp=False)
    assert fitted.mle_retvals['converged']
    if stage == 'test':
        joblib.dump((harmonic, fitted), OUT / 'time_series.joblib')
    for h in HORIZONS:
        x = features(calendar, history, h)
        train = x.iloc[:start].dropna()
        models = candidates()
        for model in models.values():
            model.fit(train, y.loc[train.index])
        if stage == 'test':
            joblib.dump(models, OUT / f'models_{h}.joblib', compress=3)
        for i in range(start, end-h+1, h):
            target = x.iloc[i:i+h]
            assert target.notna().all().all()
            preds = {k: m.predict(target) for k,m in models.items()}
            preds['Weekly repeat'] = np.resize(y.iloc[i-7:i].values,h)
            preds['Harmonic'] = seasonal_pred[i-start:i-start+h]
            preds['SARIMA'] = 1e6*np.exp(seasonal(i).filter(fitted.params).forecast(h))
            for model, values in preds.items():
                rows.extend((stage,h,model,y.index[i-1],date,y.at[date],max(float(v),0))
                            for date,v in zip(target.index,values,strict=True))
    data = pd.DataFrame(rows,columns=['split','days','model','origin','date','actual','prediction'])
    assert np.isfinite(data.prediction).all()
    data.to_csv(OUT / f'{stage}_predictions.csv',index=False)
    error = data.prediction-data.actual
    scores = data.assign(ae=error.abs(),se=error**2).groupby(['days','model']).agg(
        windows=('origin','nunique'),mae=('ae','mean'),mse=('se','mean'),mean=('actual','mean'))
    scores['wape_pct'] = 100*scores.mae/scores.pop('mean')
    scores['rmse'] = np.sqrt(scores.pop('mse'))
    scores = scores.reset_index().sort_values(['days','wape_pct'])
    scores.to_csv(OUT/f'{stage}_scores.csv',index=False)
    print(stage, scores.round(2).to_string(index=False), flush=True)
    return scores


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    inputs = load()
    validation = evaluate('validation',730,911,*inputs)
    validation.groupby('days').head(1).to_csv(OUT/'selection.csv',index=False)
    evaluate('test',911,1095,*inputs)

