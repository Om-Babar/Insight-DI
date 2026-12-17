"""Read-only inference for the exported synthetic sales models."""
import json
from datetime import date, datetime, timedelta, timezone
from itertools import combinations
from math import exp, expm1, log, sin, pi, comb
from pathlib import Path
from statistics import median, mean

MODELS = json.loads(Path(__file__).with_name("ridge.json").read_text())


def effects(day, promos, w):
    active = [p for p in promos if p.start_date <= day <= p.end_date]
    events = {"event_" + (p.festival or "").strip().lower().replace(" ", "_") for p in active}
    discount = max((p.discount_pct or 0 for p in active), default=0)
    return {
        "Weekday": w["is_weekend"]*(day.weekday()>=5)+w["midweek"]*(day.weekday() in (1,2)),
        "Quarter and early year": w["q4"]*(day.month>=10)+w["early_year"]*(day.month<=2),
        "Promotions": w["sale"]*(discount>0)+w["planned_discount_pct"]*discount
            +sum(w.get(e,0) for e in events)+w["overlap"]*(len(events)>1),
        "Payday window": w["payday"]*(day.day<=5 or day.day>=28),
        "Seasonal cycle": w["summer"]*sin(2*pi*(day.timetuple().tm_yday-70)/365.25),
    }


def explain(base, groups):
    result = {"Baseline":base}
    n = len(groups)
    for key,value in groups.items():
        rest = [v for k,v in groups.items() if k!=key]
        scale = sum(exp(sum(s))/comb(n-1,k) for k in range(n) for s in combinations(rest,k))/n
        result[key] = base*expm1(value)*scale
    return result


def festival_split(day, promos, weights, amount):
    """Allocate the existing promotion effect within its group, once per active event."""
    active = {}
    for p in promos:
        if p.start_date <= day <= p.end_date:
            key = (p.festival or "").strip().lower().replace(" ", "_")
            name = key.replace("_"," ").title() if "event_"+key in weights else "Other promotions"
            active.setdefault(name, []).append(p)
    if len(active) <= 1:
        return {k:amount for k in active}
    # Within-group Shapley on the multiplicative promotion effect, including overlap.
    def lift(keys):
        rows = [p for k in keys for p in active[k]]
        return expm1(effects(day,rows,weights)["Promotions"])
    full = lift(active)
    if abs(full)<1e-12:
        return {"Combined promotions":amount}
    result = {}
    for k in active:
        others = [v for v in active if v!=k]
        result[k] = amount/full*sum(
            (lift((*subset,k))-lift(subset))/(len(active)*comb(len(others),n))
            for n in range(len(active)) for subset in combinations(others,n))
    return result


def predict(history,promos,h):
    model = MODELS[str(h)]
    last = max(history)
    start = last+timedelta(days=1)
    end = last+timedelta(days=h)
    prior = start-timedelta(days=h)
    base = exp(model["intercept"])
    residuals = []
    required = max(model["windows"])
    for i in range(required):
        d = last-timedelta(days=i)
        if history.get(d,0)<=0:
            raise ValueError(f"Forecasting needs {required} consecutive days with sales. Missing or zero revenue on {d}.")
        residuals.append(log(history[d]/base)-sum(effects(d,promos,model["weights"]).values()))
    adjustments = [median(residuals[:w]) for w in model["windows"]]
    daily = []
    for i in range(h):
        d = start+timedelta(days=i)
        groups = effects(d,promos,model["weights"])
        parts = [explain(base,{**groups,"Recent sales":a}) for a in adjustments]
        contributions = {k:mean(p[k] for p in parts) for k in parts[0]}
        value = base*exp(sum(groups.values()))*mean(map(exp,adjustments))
        daily.append(dict(date=d,festivals=festival_split(d,promos,model["weights"],contributions["Promotions"]),predicted_value=value,lower_bound=value/model["daily"],
                          upper_bound=value*model["daily"], contributions=contributions))
    total = sum(p["predicted_value"] for p in daily)
    drivers = {k:sum(p["contributions"][k] for p in daily) for k in daily[0]["contributions"]}
    complete = all(history.get(last-timedelta(days=i),0)>0 for i in range(h))
    previous = sum(v for d,v in history.items() if prior<=d<=last) if complete else None
    hist = [dict(date=d.isoformat(),actual=v) for d,v in sorted(history.items())[-90:]]
    age = max(0,(date.today()-last).days)
    return dict(model_name=model["metrics"]["model_name"],horizon_days=h,forecast=daily,
        total_projected_revenue=total,previous_period_revenue=previous,
        expected_change_abs=total-previous if complete else None,
        expected_change_pct=100*(total/previous-1) if complete else None,
        total_lower_bound=total/model["total"],total_upper_bound=total*model["total"],
        contributions=drivers,evaluation=model["metrics"],benchmarks=[model["metrics"]],
        historical_points=hist,historical_last_30_days=hist[-30:],
        generated_at=datetime.now(timezone.utc).isoformat(),data_freshness_date=last.isoformat(),
        latest_actual_date=last.isoformat(),forecast_start_date=start.isoformat(),
        forecast_end_date=end.isoformat(),previous_period_start_date=prior.isoformat(),
        previous_period_end_date=last.isoformat(),is_data_stale=age>7,data_stale_days=age,
        scheduled_promotions=sum(p.start_date<=end and p.end_date>=start for p in promos))


def from_database(db,h,as_of=None,scenario=False,months=0):
    from sqlalchemy import text
    from fastapi import HTTPException
    if str(h) not in MODELS:
        raise HTTPException(422,"Choose 7, 30 or 90 days.")
    history = {d:float(v or 0) for d,v in db.execute(text("""
        SELECT order_date, SUM(total_amount) FROM orders WHERE order_date <= :cutoff
        GROUP BY order_date ORDER BY order_date DESC LIMIT 457
    """), {"cutoff": as_of or date.max})}
    if not history:
        raise HTTPException(422,"Import order history before forecasting.")
    if as_of and max(history) != as_of:
        raise HTTPException(422,"No orders on the requested forecast cutoff date.")
    promos = db.execute(text("""SELECT start_date,end_date,discount_pct,festival FROM promotions
        WHERE end_date>=:first AND start_date<=:last"""),
        {"first":min(history),"last":max(history)+timedelta(days=400 if months else h)}).all()
    try:
        if months:
            return monthly(history,promos,months,scenario)
        return contextual(history,promos,h,scenario)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


def simulation(h,scenario=False,months=0):
    from types import SimpleNamespace
    from fastapi import HTTPException
    if str(h) not in MODELS:
        raise HTTPException(422,"Choose 7, 30 or 90 days.")
    data = json.loads(Path(__file__).with_name("simulation.json").read_text())
    promos = [SimpleNamespace(**dict(p,start_date=date.fromisoformat(p["start_date"]),
                                     end_date=date.fromisoformat(p["end_date"]))) for p in data["promos"]]
    history = {date.fromisoformat(k):v for k,v in data["history"].items()}
    return monthly(history,promos,months,scenario) if months else contextual(history,promos,h,scenario)

CALENDAR = json.loads(Path(__file__).with_name("festival_dates.json").read_text())


def contextual(history,promos,h,scenario=False):
    """Use historical campaign duration and discount only for opt-in scenarios."""
    last = max(history)
    start, end = last+timedelta(days=1), last+timedelta(days=h)
    baseline = predict(history,promos,h)
    estimates, events = campaign_windows(promos,last,start,end)
    active = list(promos)+(estimates if scenario else [])
    result = predict(history,active,h) if scenario and estimates else baseline
    result['scheduled_promotions'] = baseline['scheduled_promotions']
    if result['previous_period_revenue'] is None:
        return result
    w = MODELS[str(h)]['weights']
    prior_neutral = projected_neutral = matched = past = 0
    missing = False
    count = 0
    changes = {}
    for point in result['forecast']:
        day = point['date']
        prev = day-timedelta(days=h)
        before = effects(prev,promos,w)
        after = effects(day,active,w)
        prior_neutral += history[prev]/exp(sum(before.values()))
        projected_neutral += point['predicted_value']/exp(sum(after.values()))
        delta = {k:after[k]-before[k] for k in after}
        delta['Underlying sales and residuals'] = log(point['predicted_value']/history[prev])-sum(delta.values())
        for k,v in explain(history[prev],delta).items():
            if k!='Baseline':
                changes[k] = changes.get(k,0)+v
        if (day.month,day.day)==(2,29):
            continue
        year_ago = day.replace(year=day.year-1)
        if year_ago not in history:
            missing = True
        else:
            past += history[year_ago]
            matched += point['predicted_value']
            count += 1
    result['comparison'] = dict(year_total=None if missing else past,
        year_pct=100*(matched/past-1) if past>0 and not missing else None,
        matched_days=count,adjusted_pct=100*(projected_neutral/prior_neutral-1),
        adjusted_previous=prior_neutral,adjusted_forecast=projected_neutral,
        changes=changes,events=events,scenario=scenario,
        calendar_available=start.year>=2021 and end.year<=2035,
        scenario_delta=result['total_projected_revenue']-baseline['total_projected_revenue'])
    return result


def campaign_windows(promos,last,start,end):
    from types import SimpleNamespace
    estimates, events = [], []
    for iso,key in CALENDAR.items():
        day = date.fromisoformat(iso)
        if day < start or day > end+timedelta(days=30):
            continue
        previous = [p for p in promos if (p.festival or '').strip().lower()==key and p.end_date<=last]
        template = max(previous,key=lambda p:p.end_date,default=None)
        duration = min(30,(template.end_date-template.start_date).days) if template else 0
        first = max(start,day-timedelta(days=duration))
        if first>end:
            continue
        confirmed = any(p.start_date<=day and p.end_date>=first for p in promos)
        discount = float(template.discount_pct or 0) if template and not confirmed else None
        events.append(dict(name=key.replace('_',' ').title(),date=iso,start=first.isoformat(),
                           discount=discount,confirmed=confirmed))
        if discount is not None:
            estimates.append(SimpleNamespace(start_date=first,end_date=day,festival=key,discount_pct=discount))
    return estimates, events


def monthly(history,promos,months,scenario):
    """Extrapolate the 90-day ensemble with a fixed origin and no future observations."""
    from calendar import monthrange
    last = max(history)
    def first(offset):
        year, month = divmod(last.month-1+offset,12)
        return date(last.year+year,month+1,1)
    def observed(start):
        days = [start+timedelta(days=i) for i in range(monthrange(start.year,start.month)[1])]
        return sum(history[d] for d in days) if all(d in history for d in days) else None
    def growth(value,ref):
        return (value/ref-1)*100 if ref else None
    estimates,events = campaign_windows(promos,last,first(1),first(months+1)-timedelta(days=1))
    active = list(promos)+(estimates if scenario else [])
    model = MODELS["90"]
    residuals = []
    for i in range(max(model["windows"])):
        d = last-timedelta(days=i)
        if history.get(d,0)<=0:
            raise ValueError("Monthly projections require 56 consecutive days of positive revenue.")
        residuals.append(log(history[d])-model["intercept"]-sum(effects(d,promos,model["weights"]).values()))
    adjustments = [median(residuals[:w]) for w in model["windows"]]
    base = exp(model["intercept"])
    level = base*mean(map(exp,adjustments))
    previous = observed(first(0))
    rows = []
    for offset in range(1,months+1):
        start = first(offset)
        length = (first(offset+1)-start).days
        value = 0
        contributions = {}
        festivals = {}
        for i in range(length):
            groups = effects(start+timedelta(days=i),active,model["weights"])
            value += level*exp(sum(groups.values()))
            promo = 0.0
            for adjustment in adjustments:
                parts = explain(base,{**groups,"Recent sales":adjustment})
                promo += parts["Promotions"]/len(adjustments)
                for key,amount in parts.items():
                    contributions[key] = contributions.get(key,0) + amount/len(adjustments)
            for name,amount in festival_split(start+timedelta(days=i),active,model["weights"],promo).items():
                festivals[name] = festivals.get(name,0)+amount
        prior = observed(first(offset-12))
        rows.append(dict(month=start.strftime("%b %Y"),forecast=value,festivals=festivals,contributions=contributions,previous=previous,
                         prior_year=prior,mom=growth(value,previous),yoy=growth(value,prior)))
        previous = value
    total = sum(r["forecast"] for r in rows)
    def period_total(offset):
        values = [observed(first(i)) for i in range(offset,offset+months)]
        return None if None in values else sum(values)
    drivers = {key:sum(r["contributions"][key] for r in rows) for key in rows[0]["contributions"]}
    return dict(cutoff=last,rows=rows,total=total,events=events,drivers=drivers,
                start=first(1),end=first(months+1)-timedelta(days=1),
                days=(first(months+1)-first(1)).days,
                previous_pct=growth(total,period_total(1-months)),
                year_pct=growth(total,period_total(-11)))
