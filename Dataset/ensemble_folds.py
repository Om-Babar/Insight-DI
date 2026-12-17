"""Regenerate only out-of-sample validation predictions for ensemble training."""
from business_forecast import DATA, CUT, HORIZONS, FOLDS, load, observations, design, run
import pandas as pd

OUT = DATA / 'ensemble'

if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    y, cal, history = load(DATA)
    daily = observations(history).iloc[:CUT]
    frames = []
    for h in HORIZONS:
        views = design(cal.iloc[:CUT], daily, h)
        for start in FOLDS:
            frames.append(run(y.iloc[:CUT], views, h, start, start+90))
        print('Completed',h,flush=True)
    pd.concat(frames).to_csv(OUT/'validation_predictions.csv',index=False)
