"""Validate a complete business snapshot before publishing any tables."""
import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from .source_schema import CANONICAL_SIGNATURES

SCHEMAS = {("orders" if k == "SALES" else k.lower()): v
           for k, v in CANONICAL_SIGNATURES.items()}
OPTIONAL = {"orders": {"promotion_id", "return_date"}}
INTEGERS = set("quantity current_stock reorder_level opening_stock units_sold "
               "restocked_units closing_stock stockout_flag impressions clicks conversions".split())
NUMBERS = INTEGERS | set("cost_price selling_price rating total_amount refund_amount "
                         "unit_price final_price discount_pct spend competitor_price "
                         "competitor_discount competitor_rating".split())


def classify(columns, data=None, methods=None, learning=None):
    from .schema_matcher import match
    table, mapping, evidence = match(columns, SCHEMAS, OPTIONAL, NUMBERS, data, learning)
    if methods is not None:
        methods.update(evidence)
    return table, mapping


def read_source(path):
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, dtype=str, keep_default_na=False)
    if path.suffix.lower() == ".xlsx":
        return pd.read_excel(path, dtype=str, keep_default_na=False)
    records = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(records, list) or not all(isinstance(row, dict) for row in records):
        raise ValueError("Expected a flat JSON array of records")
    return pd.DataFrame(records)


def standardize(raw, table, mapping, reject=None):
    frame = raw[list(mapping)].rename(columns=mapping).reindex(columns=SCHEMAS[table])
    if frame.empty:
        raise ValueError(f"Empty {table}")
    sources = {target: source for source, target in mapping.items()}
    for col in frame:
        values = frame[col].astype("string").str.strip().replace("", pd.NA)
        if col not in OPTIONAL.get(table, set()) and values.isna().any():
            if reject is None:
                raise ValueError(f"Missing {table}.{col}")
            reject(values.isna(), f"Missing {col}")
        if col == "date" or col.endswith("_date"):
            # Accept ISO and explicit Indian day-first formats only.
            dates = pd.to_datetime(values, format="%Y-%m-%d", errors="coerce")
            for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d-%m-%y", "%d/%m/%y", "%Y-%m-%d %H:%M:%S"):
                if (dates.isna() & values.notna()).any():
                    dates = dates.fillna(pd.to_datetime(values, format=fmt, errors="coerce"))
            invalid = dates.isna() & values.notna()
            if invalid.any() and reject is not None:
                reject(invalid, f"Invalid date in {sources[col]}")
            elif invalid.any():
                pos = int(invalid.argmax())
                raise ValueError(f"Invalid date in {table}.{col} (source {sources[col]}, "
                                 f"row {pos + 2}, value {values.iloc[pos][:32]!r}). "
                                 "Use YYYY-MM-DD or DD-MM-YYYY.")
            values = dates.dt.normalize()
        elif col in NUMBERS:
            if col.endswith(("price", "amount")) or col == "spend":
                values = values.str.replace(r"^(?:INR|₹)\s*", "", regex=True)
            if col == "discount_pct":
                values = values.str.removesuffix("%")
            values = pd.to_numeric(values, errors="coerce")
            invalid = values.isna() | ~np.isfinite(values) | (values < 0)
            if reject is not None:
                if col in INTEGERS:
                    invalid |= (values % 1 != 0) | (values > 2147483647)
                if invalid.any():
                    reject(invalid, f"Invalid number in {col}")
                    values = values.mask(invalid, 0)
            elif invalid.any():
                raise ValueError(f"Invalid number in {table}.{col}")
            if col in INTEGERS:
                if (values % 1 != 0).any():
                    raise ValueError(f"Fractional count in {table}.{col}")
                values = values.astype("int64")
        elif col == "order_status":
            values = values.str.lower().replace({"canceled": "cancelled"}).str.title()
        frame[col] = values
        if col == frame.columns[0]:
            repeated = values.duplicated(keep=False)
            if repeated.any() and reject is not None:
                reject(repeated, f"Conflicting {col}")
            elif repeated.any():
                rows = (np.flatnonzero(repeated)[:5] + 2).tolist()
                raise ValueError(f"Duplicate primary key in {table}.{col} "
                                 f"(source {sources[col]}, rows {rows})")
    return frame


def reconcile_inventory(stock, lines, source=""):
    """Compare whole snapshots on one basis. Never change order status or stock."""
    keys = ["product_id", "order_date"]
    sold = stock.set_index(["product_id", "date"]).units_sold
    def quantity(rows):
        return rows.groupby(keys).quantity.sum().reindex(sold.index, fill_value=0)

    delivered = quantity(lines[lines.order_status == "Delivered"])
    ordered = quantity(lines)
    reserved = quantity(lines[lines.order_status != "Cancelled"])
    candidates = {"delivered": delivered, "non_cancelled": reserved, "ordered": ordered}
    # Original generator posts every basket at checkout. For unknown sources
    # accept an alternative only if it explains the entire snapshot.
    basis = "delivered"
    if source.strip().casefold() == "original2024":
        basis = "ordered"
    elif not sold.empty:
        basis = next((k for k,v in candidates.items() if sold.eq(v).all()), basis)
    return dict(basis=basis, product_days=len(sold), inventory_units=int(sold.sum()),
                delivered_units=int(delivered.sum()), ordered_units=int(ordered.sum()),
                delivery_differences=int(sold.ne(delivered).sum()),
                mismatches=int(sold.ne(candidates[basis]).sum()))


def validate(tables, audit=None, source=""):
    for child, frame in tables.items():
        for parent, fields in SCHEMAS.items():
            key = fields[0]
            if parent != child and key in frame:
                missing = ~frame[key].dropna().isin(tables[parent][key])
                if missing.any():
                    raise ValueError(f"{missing.sum()} orphan references in {child}.{key}")
    for name, keys in {"inventory": ["product_id", "date"], "marketing": ["channel", "date"],
                       "competitors": ["competitor_name", "product_id", "date"]}.items():
        if tables[name].duplicated(keys).any():
            raise ValueError(f"Duplicate daily observations in {name}")
    orders = tables["orders"].set_index("order_id")
    items = tables["order_items"]
    stock = tables["inventory"]
    expected = items.unit_price * (1 - items.discount_pct / 100)
    if ((items.quantity <= 0) | (items.discount_pct > 100) |
            ((expected - items.final_price).abs() > 0.020001)).any():
        raise ValueError("Invalid line quantity or discounted unit price")
    totals = (items.quantity * items.final_price).groupby(items.order_id).sum().reindex(orders.index)
    if totals.isna().any() or ((orders.total_amount - totals).abs() > 0.050001).any():
        raise ValueError("Order totals do not reconcile with lines")
    if (stock.opening_stock + stock.restocked_units - stock.units_sold != stock.closing_stock).any():
        raise ValueError("Inventory balance mismatch")
    if not orders.empty:
        registered = orders.customer_id.map(tables["customers"].set_index("customer_id").registration_date)
        if (orders.order_date < registered).any() or (orders.return_date < orders.order_date).any():
            raise ValueError("Invalid registration, purchase or return chronology")
    warnings = []
    if not stock.stockout_flag.isin([0, 1]).all():
        raise ValueError("Invalid stockout flag")
    if stock.stockout_flag.nunique() < 2:
        warnings.append("Stockout target has only one class")
    lines = items.join(orders[["order_status", "order_date"]], on="order_id")
    if not stock.empty and not lines.empty:
        result = reconcile_inventory(stock, lines, source)
        if audit is not None:
            audit.update(result)
        if result["mismatches"]:
            warnings.append(f"{result['mismatches']} product-days differ from {result['basis']} quantities by order date")
    elif not stock.empty:
        warnings.append("Inventory balance checked without matching order lines")
    return warnings


def resolve_ids(tables, path):
    if not path.exists():
        return 0
    links = read_source(path)
    fields = ["table", "field", "source_id", "canonical_id"]
    if list(links.columns) != fields or links.empty:
        raise ValueError("Expected crosswalk columns " + ", ".join(fields))
    links = links.apply(lambda col: col.str.strip())
    if links.eq("").any().any() or links.duplicated(fields[:3]).any():
        raise ValueError("Empty or ambiguous crosswalk entry")
    changed = 0
    for (name, field), group in links.groupby(["table", "field"]):
        if name not in tables or field not in ("customer_id", "product_id") or field not in tables[name]:
            raise ValueError("Invalid crosswalk target")
        values = tables[name][field]
        mapping = dict(zip(group.source_id, group.canonical_id))
        if not group.source_id.isin(values).all():
            raise ValueError(f"Unknown source ID in {name}.{field}")
        resolved = values.map(mapping).fillna(values).astype("string")
        if field == SCHEMAS[name][0] and resolved.duplicated().any():
            raise ValueError("Crosswalk collapses distinct primary keys")
        changed += int(resolved.ne(values).sum())
        tables[name][field] = resolved
    return changed


def discover_links(tables):
    # Require complete value coverage. Only declared links are used for joins.
    links = []
    keys = {name: frame.iloc[:, 0] for name, frame in tables.items()}
    for child, frame in tables.items():
        for field in frame.columns[1:]:
            if not field.endswith("_id"):
                continue
            values = frame[field].dropna().unique()
            if len(values):
                for parent, ids in keys.items():
                    if child != parent and len(values) <= len(ids) and pd.Index(values).isin(ids).all():
                        links.append(dict(child=child, field=field, parent=parent,
                                          declared=field == ids.name, distinct=len(values)))
    return links


def integrate(folder):
    start = perf_counter()
    tables, profiles = {}, {}
    errors = []
    for path in sorted(folder.iterdir()):
        if not path.is_file() or path.suffix.lower() not in {".csv", ".xlsx", ".json"}:
            continue
        if path.name in {"crosswalk.csv", "bias_audit.json", "dataset_metadata.json", "final_generation_config.json",
                         "statistical_report.json", "utility_report.json", "validation_report.json",
                         "profile.json"}:
            continue
        try:
            raw = read_source(path)
            table, mapping = classify(raw.columns, raw)
            if table in tables:
                raise ValueError(f"Multiple sources for {table}, resolve overlapping IDs first")
            frame = standardize(raw, table, mapping)
        except ValueError as exc:
            errors.append(f"{path.name}: {exc}")
            continue
        tables[table] = frame
        profiles[table] = dict(source=path.name, rows=len(frame), mapping=mapping,
                               ignored=sorted(set(raw) - set(mapping)),
                               nulls=frame.isna().sum().to_dict())
    if errors:
        raise ValueError(" | ".join(errors))
    if missing := SCHEMAS.keys() - tables.keys():
        raise ValueError(f"Missing tables {sorted(missing)}")
    changed = resolve_ids(tables, folder / "crosswalk.csv")
    inventory_audit = {}
    warnings = validate(tables, inventory_audit)
    return tables, dict(inventory_audit=inventory_audit, profiles=profiles, warnings=warnings, resolved=changed,
                        relationships=discover_links(tables), rows=sum(map(len, tables.values())),
                        seconds=round(perf_counter() - start, 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, help="New directory for validated CSVs")
    args = parser.parse_args()
    data, report = integrate(args.source)
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
        for name, frame in data.items():
            frame.to_csv(args.output / f"{name}.csv", index=False)
        (args.output / "profile.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
