# Offline sales forecasting

Use only for training, validation and testing. Keep the platform on output/final.
Do not upload raw files to the platform. Synthetic IDs can overlap with simulation IDs.

Run python generate_forecast.py then python prepare_forecast.py from Dataset.
Seed 137 produces one continuous simulation. The eight raw tables follow the original
schema. Campaign windows repeat the 2024 month and day each year and are synthetic.

- train.csv covers 2021 and 2022.
- validation.csv covers January through June 2023 for model selection.
- test.csv covers July through December 2023 for final evaluation only.

Daily revenue in INR sums total_amount across all orders, matching the current
forecast service. It does not deduct refunds. Use only information available at
forecast time. Planned discount uses the largest scheduled discount each day.
For multi-day forecasts, compute sales history features only through the forecast
origin. Avoid final product stock, future returns and realized marketing results.

## Offline model comparison

From Dataset, install requirements-forecast.txt in an isolated Python 3.12 environment.
Run train_forecast.py, check_forecast.py and forecast_report.py in order.

- The benchmark folder contains separate validation and test scores and daily predictions.
- selection.csv records the lowest validation WAPE for each horizon before testing.
- models_7.joblib, models_30.joblib and models_90.joblib hold the four regression
  pipelines fitted through June 2023. time_series.joblib holds harmonic regression and SARIMA.
  Only load trusted local artifacts. No model is deployed to the app.
- Each block uses the prior day's information. The models stay fixed during each
  evaluation period. Completed blocks supply history for subsequent predictions.
  Only full, non-overlapping windows are scored. WAPE is the sum of absolute
  daily errors divided by the sum of actual daily revenue, expressed as a percent.
- Calendar features assume the promotion schedule is available in advance.
  The synthetic calendar repeats fixed dates every year. Validate again with
  real promotion plans and moving festival dates before using live forecasts.


## Optimization and repeatability

From Dataset, run replicate_forecast.py with the generator dependencies, then
optimize_forecast.py and check_optimized.py with the forecasting environment.
The second simulation uses seed 821 and stays in Dataset/.replication_821.
The original benchmark remains available for comparison.

The optimized folder contains 63 trials per horizon across five model families.
Each trial fits on all available history before each of six consecutive 90-day
periods ending June 2023. Only complete forecast windows are scored. Selection
uses the mean of the six WAPEs. Nested evaluation repeats selection using only
earlier periods to predict each of the final three periods.

Ridge won selection for each horizon. Alpha stayed at 20. The new fit uses only
scheduled campaigns, discounts and calendar indicators. The 7-day fit uses log
revenue. The other two fits use untransformed revenue and score identical dates,
so they produce identical daily predictions. Both assume a known sales calendar.

Across horizons the original July-December test averaged 12.095% WAPE before
and 12.048% after tuning. On the second simulation, the same settings were
refit using that simulation's history through June, scoring 10.493% before and
10.544% after. Nested selection averaged 11.749% versus 11.423% for original
Ridge. The benefit is inconsistent. Retain the original weekly model. Treat
the longer-horizon improvements as provisional, especially with only two
90-day test windows per simulation. Both histories use the same simulator.
No model has been deployed.
