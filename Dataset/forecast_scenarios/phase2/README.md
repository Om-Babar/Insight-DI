# Business forecasting benchmark

Run business_forecast.py and check_business_forecast.py from Dataset with
the forecasting environment. All results are offline. The default application
and the original training benchmark still use their existing inputs.

## Selection and results

Six expanding training periods with 90-day evaluation windows were used for
selection through June 2023. Average validation WAPE was 15.23% for the chosen
settings. Final fits use data through June. The test covers complete consecutive
windows starting 1 July 2023. WAPE sums absolute daily errors and divides by
total actual booked revenue. The headline averages the three horizons equally.

| Days | Windows | Prior settings refit | Selected model | Test WAPE |
|---|---:|---:|---|---:|
| 7 | 26 | 29.19% | Adaptive Ridge 35 | 11.14% |
| 30 | 6 | 27.79% | Adaptive Ridge 35 | 10.92% |
| 90 | 2 | 27.79% | Adaptive Ridge 56 | 11.77% |

The previous Ridge settings scored 28.25% on these scenarios. The selected
models scored 11.28%. The historical 12.05% came from a different simulation.
Two long windows give little evidence about future 90-day accuracy.

## How to reproduce a prediction

Use the saved joblib entry for the selected name. Each entry stores the
estimator, feature view, log flag and correction window. For adaptive models,
predict log revenue from calendar and scheduled promotion inputs. Before each
forecast, add the median log prediction error from the previous 35 or 56
completed days and exponentiate. Recompute this correction each window.
The check script independently replays all selected predictions with future
observations hidden. The estimator alone omits the correction.

Other candidates tested historical marketing conversion, stock availability,
competitor offers, order patterns and basket mix. The selected models depend
on calendar inputs and past sales errors. They assume known promotions
and no access to the simulator audit. No claim of real-world accuracy is made.
