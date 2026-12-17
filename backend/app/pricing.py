"""Advisory per-unit pricing. No product writes."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from statistics import median

CENT = Decimal("0.01")


def recommend(price, cost, stock, offers, basis, minimum=20, now=None):
    now = now or datetime.now(timezone.utc)
    fresh = []
    for o in offers:
        if basis == "exact":
            if o["match"] != "Exact match":
                continue
        elif o["match"] != "Similar" or o["price_band"] != "Within range":
            continue
        try:
            age = now - datetime.fromisoformat(o["scraped_at"])
        except (KeyError, TypeError, ValueError):
            continue
        if timedelta(0) <= age <= timedelta(hours=48) and o["price"] > 0:
            fresh.append(o)
    active = [o for o in fresh if o["stock_status"] in ("In Stock", "Limited Stock")]
    unavailable = sum(o["stock_status"] == "Out of Stock" for o in fresh)
    mid = median([Decimal(str(o["price"])) for o in active]) if active else None
    result = dict(action="Wait", count=len(active), reference=float(mid) if mid else None,
                  floor=None, current=None, suggested=None, margin=None, profit=None, delta=None,
                  opportunity=None)
    if stock and stock > 0 and unavailable:
        result["opportunity"] = f"{unavailable} competing listing(s) out of stock. Highlight your availability."
    if any((o.get("change_pct") or 0) <= -5 for o in active) and not result["opportunity"]:
        result["opportunity"] = "A competing price fell at least 5%. Check whether the discount is temporary."

    def finish(action, reason, target=None):
        if target is not None:
            assert target >= floor
            result.update(suggested=float(target), margin=margin(target),
                          profit=float(target-c), delta=float(target-p))
        return dict(result, action=action, reason=reason)

    if not price or price <= 0 or not cost or cost <= 0:
        return finish("Wait", "Selling price and positive unit cost are required to protect margin.")
    p, c = Decimal(str(price)), Decimal(str(cost))
    floor = (c * 100 / (100-minimum)).quantize(CENT, rounding=ROUND_CEILING)

    def margin(value):
        return round(float(100*(value-c)/value), 2)

    result.update(current=margin(p), floor=float(floor))
    if stock is not None and stock <= 0:
        return finish("Restock", "No stock available. Review replenishment before changing price.")
    if p < floor:
        return finish("Protect margin", "Current price is below your margin floor. Review cost or raise to at least the floor.", floor)
    if not mid or (basis == "similar" and len(active)<2):
        return finish("Wait", "Need one exact or two similar available listings from the last 48 hours.")
    if p > mid * Decimal("1.05"):
        trial = max(mid, p * Decimal("0.95")).quantize(CENT, rounding=ROUND_HALF_UP)
        target = max(floor, trial)
        if target >= p:
            return finish("Hold", "A reduction would breach your margin floor.", p)
        return finish("Test lower", "Above the median. Test a smaller discount to preserve margin." if trial < floor
                      else "Above the median. Test a reduction of up to 5% to compete.", target)
    if p < mid * Decimal("0.95"):
        target = min(mid,p * Decimal("1.05")).quantize(CENT, rounding=ROUND_HALF_UP)
        return finish("Test higher", "Below the median. Test up to 5% higher and monitor units sold.", target)
    return finish("Hold", "Within 5% of the median. Keep the current price.", p)
