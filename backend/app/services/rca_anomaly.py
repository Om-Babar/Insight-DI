"""Rolling, past-only daily anomaly detection for measured RCA metrics."""
from datetime import timedelta
import numpy as np
from sklearn.ensemble import IsolationForest
from statsmodels.tsa.seasonal import STL

WEEK = timedelta(days=7)
WINDOW = 84
MIN_HISTORY = 28


def baseline(values, day):
    # Use complete weeks. Missing observations are never interpreted as zero.
    history = []
    for offset in range(1, WINDOW + 1):
        value = values.get(day - timedelta(days=offset))
        if value is None:
            break
        history.append(value)
    if len(history) >= MIN_HISTORY:
        series = np.asarray(history[:len(history)//7*7][::-1], dtype=float)
        # Robust STL can lose endpoint weights on an exact repeated trend.
        weekly_delta = series[7:] - series[:-7]
        if np.ptp(weekly_delta) < 1e-7:
            return float(series[-7]+np.median(weekly_delta)), "Repeating weekly trend"
        fit = STL(series, period=7, seasonal=13, robust=True).fit()
        # Estimate the next trend increment from the preceding fortnight.
        trend = fit.trend[-1] + np.median(np.diff(fit.trend[-14:]))
        seasonal = np.median(fit.seasonal[-28::7])
        return float(trend + seasonal), "Weekly STL"
    peers = [values[day-WEEK*i] for i in range(1,13) if day-WEEK*i in values]
    if len(peers) >= 4:
        return float(np.median(peers)), "Weekday median"
    return None, None


def detect(values, split, *, rate=False, allow_negative=False):
    results = []
    past = []
    forest = None
    block = None
    for day, actual in sorted(values.items()):
        expected, method = baseline(values, day)
        if expected is None:
            continue
        if not allow_negative:
            expected = max(0., expected)
        if rate:
            expected = min(expected, 100.)
        error = actual - expected
        features = [error, actual-values[day-WEEK]] if day-WEEK in values else None
        past = [p for p in past if (day-p[0]).days <= WINDOW+13]
        if day >= split:
            z = mad = score = None
            reasons = []
            errors = np.array([p[1] for p in past if (day-p[0]).days <= WINDOW])
            if len(errors) >= 14:
                center = np.median(errors)
                mad = float(np.median(abs(errors-center)))
                if mad > 1e-7:
                    z = float((error-center)/(1.4826*mad))
                    if abs(z) >= 3.5:
                        reasons.append("Robust Z")
                elif np.ptp(errors) < 1e-7 and abs(error-center) > 1e-6:
                    reasons.append("Break from flat baseline")
            # Refit at fixed fortnight boundaries, using only earlier observations.
            current_block = day.toordinal()//14
            if current_block != block:
                block = current_block
                forest = None
            if forest is None:
                train = [p[2] for p in past if p[2] is not None and block*14-WINDOW <= p[0].toordinal() < block*14]
                if len(train) >= 42 and np.ptp(train,axis=0).max() > 1e-7:
                    forest = IsolationForest(n_estimators=80, contamination=.03,
                                             random_state=42, n_jobs=1).fit(train)
            if forest is not None and features is not None:
                score = float(-forest.decision_function([features])[0])
                if score > 0:
                    reasons.append("Isolation Forest")
            tested = bool(reasons) or z is not None or score is not None or (
                len(errors)>=14 and np.ptp(errors)<1e-7)
            flag = bool(reasons) if tested else None
            critical = len(reasons)>1 or (z is not None and abs(z)>=5)
            results.append(dict(date=day.isoformat(),day_name=day.strftime("%A"),actual=actual,
                expected=round(expected,4),deviation_abs=round(error,4),
                deviation_pct=round(100*error/abs(expected),2) if abs(expected)>1e-7 else None,
                method=method,mad=mad,robust_z=z,isolation_score=score,signals=reasons,
                is_anomaly=flag,flag=actual if flag else None,
                severity="critical" if critical else "warning" if flag else "normal" if tested else "unscored"))
        past.append((day,error,features))
    return results

