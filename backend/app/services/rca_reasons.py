"""Explain a sales difference using an exact volume and basket-value bridge."""
from app.services.rca_metrics import measures


def explain_sales(frame, day, metric, expected):
    history = [measures(group) for d, group in frame.groupby("day")
               if d < day and d.weekday() == day.weekday()]
    current = measures(frame[frame.day == day])
    if not history:
        return None
    usual = {k: sum(row[k] for row in history)/len(history)
             for k in current if current[k] is not None and all(row[k] is not None for row in history)}
    gross_only = metric == "gross_revenue"
    if gross_only and "gross_revenue" not in usual:
        return None
    rows = []

    def add(name, before, after, impact, unit):
        rows.append(dict(name=name, before=before, after=after, impact=impact, unit=unit))

    # Weight historical baskets by order count. Value volume at historical
    # prices, then apply per-basket changes to today's fulfilled orders.
    count, base = current["fulfilled"], usual["fulfilled"]
    detailed = "gross_revenue" in usual
    fields = [("gross_revenue","Gross basket value",1)]
    if not gross_only:
        fields += [("discounts","Discount per basket",-1), ("adjustment","Other charges per basket",1)]
        if not detailed:
            fields = [("paid","Paid per basket before refunds",1)]
    def amount(data, field):
        if field == "paid":
            return data["revenue"] + data["refunds"]
        return data[field]

    volume = 0
    for field, label, sign in fields:
        before = amount(usual, field)/base if base else None
        after = amount(current, field)/count if count else None
        price = before if base else (after or 0)
        volume += sign * (count-base)*price
        if count and base:
            add(label,before,after,sign*count*(after-before),"money")
    add("Fulfilled orders",base,count,volume,"orders")
    if not gross_only:
        add("Total refunds",usual["refunds"],current["refunds"],usual["refunds"]-current["refunds"],"money")
    add("Weekday average vs seasonal expectation",expected,usual[metric],usual[metric]-expected,"money")
    rows.sort(key=lambda row: -abs(row["impact"]))
    return dict(actual=current[metric], expected=expected, factors=rows,
                cancellations=current["cancelled"], usual_cancellations=usual["cancelled"],
                placed=current["order_count"], usual_placed=usual["order_count"])
