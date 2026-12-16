"""Conservative schema inference using domain terms, spelling and column samples."""
import re
from difflib import SequenceMatcher
from functools import lru_cache

import pandas as pd

from .source_schema import SYNONYM_MAP, normalize, _tokens, semantic_hint

TERMS = {
    "buyer": "customer", "client": "customer", "shopper": "customer",
    "identifier": "id", "code": "id", "number": "id", "no": "id",
    "item": "product", "article": "product", "merchandise": "product",
    "invoice": "order", "transaction": "order", "purchase": "order",
    "qty": "quantity", "units": "quantity", "count": "quantity",
    "pct": "percent", "percentage": "percent", "dt": "date",
    "advertising": "ad", "advertisement": "ad", "expenditure": "spend",
    "rival": "competitor", "promo": "promotion", "coupon": "promotion",
    "beginning": "opening", "ending": "closing", "balance": "stock",
    "registered": "registration", "municipality": "city", "province": "state",
}
# Only explicitly equivalent concepts may match by token composition.
CONCEPTS = {
    "customer_id": ["customer id"], "product_id": ["product id"],
    "order_id": ["order id"], "order_item_id": ["order product id", "order line id"],
    "order_date": ["order date"], "registration_date": ["registration date"],
    "quantity": ["quantity ordered", "order quantity", "quantity purchased"],
    "discount_pct": ["discount percent"], "promotion_id": ["promotion id"],
    "product_name": ["product name"], "competitor_name": ["competitor name"],
    "competitor_price": ["competitor price"], "spend": ["ad spend", "marketing spend"],
    "opening_stock": ["opening stock"], "closing_stock": ["closing stock"],
    "total_amount": ["order total amount", "order amount total"],
    "city": ["city"], "state": ["state"],
}
BLOCK = {"id", "amount", "revenue", "price", "cost", "total", "value", "date",
         "age", "customer", "name", "description", "cogs", "leads", "group", "tier"}


@lru_cache(maxsize=256)
def labels(field):
    return {normalize(x) for x in [field, *SYNONYM_MAP.get(field, [])]
            if x == field or normalize(x) not in BLOCK | {"quantity"}}


def compatible(series, field, numbers):
    if series is None:
        return True
    sample = series.head(100).dropna().astype("string").str.strip()
    sample = sample[sample.ne("")]
    if sample.empty:
        return False
    if field in numbers:
        sample = sample.str.replace(r"^(?:INR|₹)\s*", "", regex=True).str.removesuffix("%")
        valid = pd.to_numeric(sample, errors="coerce").notna()
    elif field.endswith("_date") or field == "date":
        valid = sample.str.match(r"^\d{1,4}[-/]\d{1,2}[-/]\d{2,4}(?: .*)?$")
    elif field.endswith("_id"):
        valid = sample.str.fullmatch(r"[\w./-]{1,50}")
    else:
        valid = sample.str.contains(r"[A-Za-z]")
    return valid.mean() >= 0.8


def infer(header, fields):
    token = normalize(header)
    if token in BLOCK or len(token) > 100:
        return None
    terms = sorted(TERMS.get(t, t) for t in _tokens(header))
    concepts = [f for f in fields if any(terms == sorted(c.split()) for c in CONCEPTS.get(f, []))]
    if len(concepts) == 1:
        return concepts[0], "domain terms"
    if len(token) < 6:
        return None
    scores = []
    for field in fields:
        score = max((SequenceMatcher(None, token, x, autojunk=False).ratio()
                     for x in labels(field) if abs(len(token)-len(x)) <= 2 and len(x) >= 6),
                    default=0)
        scores.append((score, field))
    scores.sort(reverse=True)
    best, field = scores[0]
    if best - scores[1][0] < 0.08:
        return None
    if best >= 0.9:
        return field, "spelling"
    if best >= 0.84 and semantic_hint(header, fields) == field:
        return field, "semantic + spelling"
    return None


def match(columns, schemas, optional, numbers, data=None, learning=None):
    if len(columns) != len(set(columns)) or any(not isinstance(c, str) for c in columns):
        raise ValueError("Invalid or repeated headers")
    candidates = []
    for table, fields in schemas.items():
        lookup = {x: f for f in fields for x in labels(f)}
        lookup.update({normalize(f): f for f in fields})
        mapping = {c: lookup[normalize(c)] for c in columns if normalize(c) in lookup}
        methods = {c: "canonical" if normalize(c) == normalize(f) else "alias" for c,f in mapping.items()}
        required = set(fields) - optional.get(table, set())
        anchors = len(required.intersection(mapping.values()))
        if anchors >= 2:
            for col in columns:
                if col in mapping:
                    continue
                guess = infer(col, fields)
                if guess and compatible(data[col] if data is not None else None, guess[0], numbers):
                    mapping[col], methods[col] = guess
        if learning and len(required.intersection(mapping.values())) >= max(3, len(required) // 2 + 1):
            learning.augment(table, fields, required, mapping, methods)
        missing = required.difference(mapping.values())
        if not missing and any(re.fullmatch(r".+\.\d+", c) and c.rsplit(".", 1)[0] in mapping for c in columns):
            raise ValueError("Multiple columns share a header")
        if not missing:
            candidates.append((table, mapping, methods))
    if len(candidates) != 1:
        raise ValueError("Ambiguous or incomplete schema")
    table, mapping, methods = candidates[0]
    if len(mapping) != len(set(mapping.values())):
        raise ValueError(f"Multiple columns map to the same {table} field")
    if learning and learning.entity != table:
        learning.lookup(table)
    return table, mapping, methods
