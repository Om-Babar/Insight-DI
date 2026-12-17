"""Produce chronological daily targets for offline use only."""
import json
import pandas as pd
from generate_forecast import OUT, ROOT


def build_splits(output=OUT, expected_orders=300000):
    raw = output / 'raw'
    report = json.loads((output / 'validation_report.json').read_text())
    if not report['hard_gates_passed']:
        raise ValueError('Raw data failed validation')
    reference = ROOT / 'output' / 'final'
    for path in reference.glob('*.csv'):
        if list(pd.read_csv(path, nrows=0)) != list(pd.read_csv(raw / path.name, nrows=0)):
            raise ValueError(f'Schema mismatch for {path.name}')
    orders = pd.read_csv(raw / 'orders.csv', parse_dates=['order_date'])
    daily = orders.groupby('order_date').total_amount.sum().round(2).to_frame('daily_revenue')
    daily.index.name = 'date'
    if len(orders) != expected_orders or not daily.index.equals(pd.date_range('2021-01-01','2023-12-31')):
        raise ValueError('Unexpected order count or missing dates')
    daily['day_of_week'] = daily.index.dayofweek
    daily['month'] = daily.index.month
    daily['is_weekend'] = (daily.index.dayofweek >= 5).astype(int)
    daily['planned_discount_pct'] = 0.0
    promos = pd.read_csv(raw / 'promotions.csv')
    if promos.start_date.str[:4].value_counts().to_dict() != dict.fromkeys(['2021','2022','2023'],9):
        raise ValueError('Expected nine promotions each year')
    for row in promos.itertuples():
        window = slice(row.start_date, row.end_date)
        daily.loc[window,'planned_discount_pct'] = daily.loc[window,'planned_discount_pct'].clip(lower=row.discount_pct)
    for name, start, end in [('train','2021-01','2022-12'),
                             ('validation','2023-01','2023-06'),
                             ('test','2023-07','2023-12')]:
        part = daily.loc[start:end]
        part.to_csv(output / f'{name}.csv')
        print(name, len(part), part.index.min(), part.index.max())


if __name__ == '__main__':
    build_splits()
