"""Compare only observed prices, with identity and alternative benchmarks kept separate."""
from statistics import median


def discount(row):
    # Older snapshots also encode an unknown discount as zero.
    mrp = row.get("original_price")
    if mrp and mrp >= row["price"]:
        return round(100 * (1 - row["price"] / mrp), 2)
    pct = row.get("discount_pct")
    return pct if pct and 0 < pct < 100 else None


def movement(row, previous):
    old = previous.get("price") if previous else None
    current = discount(row)
    prior = discount(previous) if previous else None
    return dict(previous_price=old, previous_at=previous.get("scraped_at") if previous else None,
                change=round(row["price"] - old, 2) if old else None,
                change_pct=round(100 * (row["price"] / old - 1), 2) if old else None,
                discount=current, previous_discount=prior,
                discount_change=round(current-prior, 2) if None not in (current, prior) else None)


def benchmark(price, offers):
    if not price or not offers:
        return None
    values = [item["price"] for item in offers]
    mid = median(values)
    gap = round(100 * (price / mid - 1), 2)
    position = "Above" if gap > 5 else "Below" if gap < -5 else "Aligned"
    return dict(count=len(values), minimum=min(values), maximum=max(values),
                median=round(mid, 2), gap=round(price-mid, 2), gap_pct=gap,
                cheaper=sum(v < price for v in values), position=position)


def analyze(price, offers):
    active = [o for o in offers if o["stock_status"] in ("In Stock", "Limited Stock") and o["price"] > 0]
    return dict(exact=benchmark(price, [o for o in active if o["match"] == "Exact match"]),
                similar=benchmark(price, [o for o in active if o["match"] == "Similar"
                                          and o["price_band"] == "Within range"]))
