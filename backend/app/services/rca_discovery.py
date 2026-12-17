"""Past-only attribution of daily changes. Each dimension is a separate decomposition."""
from datetime import timedelta

import pandas as pd
from sqlalchemy import text

from app.services.rca_anomaly import WINDOW
from app.services.rca_metrics import DIMS, LABELS, daily, load, measures


def contributions(group, metric):
    net = (group.paid - group.refund) / 100
    if metric == "revenue":
        return net
    if metric == "gross_profit":
        return net - group.cost / 100
    if metric == "gross_revenue":
        return group.gross / 100
    # Split a basket across its selected lines so each order counts exactly once.
    share = 1 / group.groupby("order_id").order_id.transform("size")
    if metric == "order_count":
        return share
    if metric == "cancellation_rate":
        return 100 * share * group.cancelled / group.order_id.nunique()
    fulfilled = group.loc[group.fulfilled, "order_id"].nunique()
    if metric == "aov":
        return net / fulfilled
    return 100 * share * group.returned / fulfilled


def context_lines(db, metric, start, day, filters):
    args = dict(start=start, end=day)
    if metric == "marketing_spend":
        sql = "SELECT date AS day, channel AS ad_channel, spend AS value FROM marketing WHERE date BETWEEN :start AND :end AND spend IS NOT NULL"
        dims = ["ad_channel"]
    else:
        sql = """SELECT i.date AS day, i.product_id, p.product_name, p.category,
                 CASE WHEN i.closing_stock>0 THEN 100.0 ELSE 0 END AS value
                 FROM inventory i LEFT JOIN products p ON p.product_id=i.product_id
                 WHERE i.date BETWEEN :start AND :end AND i.closing_stock IS NOT NULL"""
        dims = ["product_id", "category"]
        for key, column in (("product_id", "i.product_id"), ("category", "p.category")):
            if filters.get(key):
                sql += f" AND {column}=:{key}"
                args[key] = filters[key]
    frame = pd.read_sql(text(sql), db.connection(), params=args)
    frame["day"] = pd.to_datetime(frame.day).dt.date
    if metric == "availability":
        frame["value"] /= frame.groupby("day").value.transform("size")
    return frame, dims


def attribute(frame, dims, day, point, drill=None, key=None):
    sample = frame[frame.day.map(lambda d: d <= day and d.weekday() == day.weekday())].copy()
    n = sample.loc[sample.day < day, "day"].nunique()
    if not n or not (sample.day == day).any():
        raise ValueError("No comparable observations for this date.")
    sample["actual"] = sample.value.where(sample.day == day, 0)
    sample["usual"] = sample.value.where(sample.day != day, 0) / n
    # The detector rounds daily ratios before scoring. Keep that rounding
    # in the bridge to the published deviation, never in a single product.
    adjustment = point["deviation_abs"] - float(sample.actual.sum() - sample.usual.sum())
    for dim in dims:
        sample[dim] = sample[dim].fillna("").astype(str)
    if drill is not None:
        if drill not in dims or key is None:
            raise ValueError("Invalid breakdown filter.")
        sample = sample[sample[drill] == key]
        if sample.empty:
            raise ValueError("Group not found.")
    direction = 1 if point["deviation_abs"] >= 0 else -1
    groups = {}
    for dim in dims:
        rows = []
        for code, part in sample.groupby(dim):
            actual, usual = float(part.actual.sum()), float(part.usual.sum())
            label = code or "Unassigned"
            if dim == "product_id" and part.product_name.notna().any():
                label = f"{part.product_name.dropna().iloc[0]} ({label})"
            delta = actual - usual
            rows.append(dict(key=code, label=label, actual=actual, usual=usual,
                             delta=delta, effect="Neutral" if abs(delta)<1e-8 else
                             ("Driver" if direction*delta > 0 else "Offset")))
        groups[dim] = sorted(rows, key=lambda row: -abs(row["delta"]))
    return dict(days=n, adjustment=adjustment, groups=groups,
                change=float(sample.actual.sum()-sample.usual.sum()),
                deviation=point["deviation_abs"])


def discover(db, day, metric, filters, drill=None, key=None):
    if metric not in LABELS:
        raise ValueError("Unknown metric.")
    start = day - timedelta(days=WINDOW)
    context = metric in ("availability", "marketing_spend")
    if context:
        if filters.get("channel") or filters.get("customer_segment") or (
                metric == "marketing_spend" and any(filters.values())):
            raise ValueError("This metric cannot be split by those filters.")
        frame, dims = context_lines(db, metric, start, day, filters)
    else:
        frame, dims = load(db, start, day, filters), list(DIMS)
    points = daily(db, frame, metric, day, day, filters)
    if not points:
        raise ValueError("Insufficient history for this date.")
    if not context:
        parts = [group.assign(value=contributions(group, metric))
                 for d, group in frame.groupby("day")
                 if d.weekday() == day.weekday() and measures(group)[metric] is not None]
        frame = pd.concat(parts)
    result = attribute(frame, dims, day, points[-1], drill, key)
    if drill is None and metric in ("revenue", "gross_revenue"):
        from app.services.rca_reasons import explain_sales
        reasons = explain_sales(frame, day, metric, points[-1]["expected"])
        if reasons:
            reasons["promotions"] = list(db.scalars(text(
                "SELECT DISTINCT COALESCE(festival, 'Promotion') FROM promotions "
                "WHERE start_date <= :day AND end_date >= :day ORDER BY 1"), {"day": day}))
            result["reasons"] = reasons
    if metric == "revenue" and drill is None and not any(filters.values()):
        from app.services.rca_model import explain
        result["model"] = explain(db, day)
    return result
