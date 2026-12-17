# Offline scenario dataset

Use this folder only for model development. Do not upload these records to the
platform. The 2024 platform data and the first forecasting benchmark stay separate.

Run python generate_scenarios.py, then python check_scenarios.py from Dataset
using the generator dependencies. The eight CSVs in raw use the original schemas.
The 300,000 target counts attempted baskets. An unavailable item blocks the
whole basket. The number of accepted orders therefore varies.

## What changes over time

- 2021 supplies a reference year. The generator retains weekend and seasonal
  patterns, promotions, product preferences, customer segments and marketing.
- In April through August 2022, simulated rivals cut prices by 14% and the
  business gets a lower share of demand. Quoted prices carry forward.
- During 2023 the marketing budget gradually rises up to 40% above the base
  budget. The store expands and customer preference shifts toward electronics.
- Each year has nine campaigns. Four festival windows and two flash sales move
  by different amounts. Dates are simulated, not historical holiday records.
- The first five days and the last few days of each month get higher demand
  weights. Advertising effectiveness changes every 30 days. Simulated hot days
  increase the relative popularity of beauty and personal care products.
- 2,000 shoppers join on dates sampled throughout the three years.
- Supply delays affect electronics, fashion and beauty in October-November
  2022 and June 2023. Restocks arrive after sales. Cancelled orders consume no
  stock. Pending orders reserve stock. The archived scenario excludes return receipts. New runs restore resellable units on the return date.

## Safe use for forecasting

Train on 2021-22, validate on January-June 2023 and test on July-December 2023.
The daily target is total booked order value in INR, including cancellations
and before refunds, to match the existing forecasting endpoint. Calendar and
planned discount fields assume an advance schedule.

Use load(ROOT / '..' / 'forecast_scenarios') from train_forecast for offline
inputs. The default benchmark continues to use forecast_offline.
Never feed simulation_audit.csv into the model. It contains hidden simulation
inputs and realized losses. Only use past observations of orders, stock and
spend. Product current_stock is the closing balance at the end of 2023.

The generator distributes a fixed total of attempted baskets. Scenario weights
are assumptions, not estimates of causal effects or guaranteed changes in sales.
The checks report compares observed groups without controlling for confounders.

