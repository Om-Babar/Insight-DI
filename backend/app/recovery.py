"""Keep clean rows, isolate failed dependencies and revalidate before publishing."""
import hashlib
import json
from collections import Counter
from zipfile import BadZipFile

import pandas as pd
from sqlalchemy import select, delete

from app.schema_learning import Learning
from app.integration import (NUMBERS, SCHEMAS, classify, discover_links, read_source,
                             resolve_ids, standardize, validate)
from app.incremental import compare, FIXED
from app.entity_resolution import resolve_entities
from app.models import Base
from app.models.upload import Quarantine


def recover(folder, conn, digest, persist, source=""):
    source_label = source
    learners, drift = {}, {}

    frames, raw, profiles, failures = {}, {}, {}, {}
    counts = Counter()
    duplicates = 0
    held = []

    def hold(source, reason, payload):
        counts[f"{source} - {reason}"] += 1
        if persist:
            token = json.dumps([digest, source, payload], sort_keys=True).encode()
            held.append(dict(retryable=False, fingerprint=hashlib.sha256(token).hexdigest(),
                             source=source, reason=reason[:255], payload=payload))

    for path in sorted(folder.iterdir()):
        if path.name == "crosswalk.csv":
            continue
        learner = None
        try:
            data = read_source(path)
            scope = ("label:" + source if source else "file:" + path.stem).casefold()
            learner = Learning(conn, scope, data, NUMBERS)
            methods = {}
            name, mapping = classify(data.columns, data, methods, learner)
            if name in frames:
                raise ValueError("Multiple files for one table")
            clean = data.drop_duplicates()
            issues = pd.Series("", index=clean.index, dtype="object")

            def reject(mask, reason):
                issues.loc[mask & issues.eq("")] = reason

            frame = standardize(clean, name, mapping, reject)
        except (ValueError, TypeError, BadZipFile, KeyError) as exc:
            if learner and learner.entity and learner.entity not in frames:
                drift[path.name] = learner.record({}, {}, False, persist, digest)
            import base64
            hold(path.name, "Unreadable or unsupported schema", {
                "file": base64.b64encode(path.read_bytes()).decode() if persist else "",
                "error": str(exc)[:500]})
            continue
        learners[name] = learner
        duplicates += len(data) - len(clean)
        frames[name], raw[name], failures[name] = frame, clean, issues
        profiles[name] = dict(source=path.name, rows=len(clean), mapping=mapping, methods=methods,
                              ignored=sorted(set(data) - set(mapping)),
                              nulls=frame.isna().sum().to_dict(),
                              duplicates=len(data) - len(clean))

    changed = resolve_ids(frames, folder / "crosswalk.csv")
    aliases, matches, links_to_save, keys_to_save = resolve_entities(conn, frames, raw, failures, profiles)
    # Reconcile previously deferred rows with this delivery, including aliases
    # and crosswalks already applied when each row was first received.
    pending = {}
    query = select(Quarantine.__table__).where(Quarantine.retryable.is_(True))
    if persist:
        query = query.with_for_update()
    for row in conn.execute(query).mappings():
        payload = row["payload"]
        if "canonical" in payload:
            pending.setdefault(payload["table"], []).append((row["fingerprint"], payload["canonical"]))
    prior = {}
    prior_versions = {}
    for name, entries in pending.items():
        fields = SCHEMAS[name]
        saved = pd.DataFrame([values for _, values in entries], columns=fields)
        restored = standardize(saved, name, {f: f for f in fields}, lambda mask, reason: None)
        restored.index = range(-len(restored), 0)
        prior_versions[name] = {idx: values["source_version"] for idx, (_, values)
                                in zip(restored.index, entries) if "source_version" in values}
        prior[name] = dict(zip(restored.index, [key for key, _ in entries]))
        if name not in frames:
            profiles[name] = dict(source=f"{name}.json", rows=0, mapping={}, methods={}, ignored=[], nulls={})
            frames[name] = restored
            failures[name] = pd.Series("", index=restored.index, dtype=object)
        else:
            frames[name] = pd.concat([restored, frames[name]])
            failures[name] = failures[name].reindex(frames[name].index, fill_value="")
        combined = frames[name]
        identical = combined.duplicated()
        duplicates += int(identical.sum())
        frames[name] = combined.loc[~identical]
        failures[name] = failures[name].loc[~identical]
        conflict = frames[name][fields[0]].duplicated(keep=False)
        failures[name].loc[conflict] = "Conflicting pending identifier"

    for entity, field in (("customers", "customer_id"), ("products", "product_id")):
        blocked = set(frames[entity].loc[failures[entity].ne(""), field]) if entity in frames else set()
        for name, frame in frames.items():
            if name == entity or field not in frame:
                continue
            if blocked:
                failures[name].loc[frame[field].isin(blocked)] = "Conflicting parent identity"
            if aliases[entity]:
                mapped = frame[field].map(aliases[entity])
                hits = mapped.notna()
                changed += int(hits.sum())
                matches["linked references"] += int(hits.sum())
                frame.loc[hits, field] = mapped[hits]
    tables = {n: pd.DataFrame(columns=fields) for n, fields in SCHEMAS.items()}
    plans = {}
    bad_orders = set()

    def remove(name, mask, reason):
        frame = tables[name]
        indices = frame.index[mask.fillna(True)]
        failures[name].loc[indices] = reason
        tables[name] = frame.drop(indices)

    for name, frame in frames.items():
        model = Base.metadata.tables[name]
        for col in frame:
            limit = getattr(model.c[col].type, "length", None)
            if limit:
                failures[name].loc[frame[col].str.len() > limit] = f"Too long: {col}"
        tables[name] = frame.loc[failures[name].eq("")].copy()
        source = raw.get(name, pd.DataFrame())
        if name in FIXED and "source_version" in source:
            profiles[name]["ignored"].remove("source_version")
        plans[name] = compare(conn, model, frame, source, failures[name], persist, prior_versions.get(name, {}))
        tables[name] = frame.loc[failures[name].eq("")].copy()
        if name == "inventory":
            v = tables[name]
            remove(name, ~v.stockout_flag.isin([0, 1]) |
                   (v.opening_stock + v.restocked_units - v.units_sold != v.closing_stock),
                   "Invalid stock balance or flag")
        if name == "order_items":
            i = tables[name]
            remove(name, (i.quantity <= 0) | (i.discount_pct > 100) |
                   ((i.unit_price * (1 - i.discount_pct / 100) - i.final_price).abs() > 0.020001),
                   "Invalid quantity or discount")
        grain = {"inventory": ["product_id", "date"], "marketing": ["channel", "date"],
                 "competitors": ["competitor_name", "product_id", "date"]}.get(name)
        if grain:
            remove(name, tables[name].duplicated(grain, keep=False), "Conflicting daily observation")

    # Fetch only referenced master records absent from this upload.
    context = {}
    for name in ("customers", "products", "promotions"):
        key = SCHEMAS[name][0]
        refs = set()
        for child, frame in tables.items():
            if child != name and key in frame:
                refs.update(frame[key].dropna().unique())
        missing = list(refs.difference(frames[name][key] if name in frames else []))
        model = Base.metadata.tables[name]
        records = []
        for start in range(0, len(missing), 2000):
            records.extend(conn.execute(select(model).where(
                model.c[key].in_(missing[start:start+2000]))).mappings().all())
        if records:
            context[name] = tables[name]
            master = pd.DataFrame(records, columns=SCHEMAS[name])
            if name == "customers":
                master["registration_date"] = pd.to_datetime(master.registration_date)
            tables[name] = pd.concat([tables[name], master], ignore_index=True)

    for name in frames:
        if name in ("products", "customers", "promotions"):
            continue
        for parent in ("products", "customers", "promotions"):
            key = SCHEMAS[parent][0]
            if key in tables[name]:
                ids = tables[name][key]
                remove(name, ids.notna() & ~ids.isin(tables[parent][key]), f"Missing {key} reference")
    if "order_items" in frames:
        bad_orders.update(frames["order_items"].loc[failures["order_items"].ne(""), "order_id"])
    if "orders" in frames:
        o, i = tables["orders"], tables["order_items"]
        amounts = (i.quantity * i.final_price).groupby(i.order_id).sum()
        expected = o.order_id.map(amounts)
        registration = o.customer_id.map(tables["customers"].set_index("customer_id").registration_date)
        waiting = (expected.isna() | (expected < o.total_amount - 0.050001)) & ~o.order_id.isin(bad_orders)
        waiting &= ~((o.order_date < registration) | (o.return_date < o.order_date))
        remove("orders", waiting, "Waiting for order items")
        remove("orders", (o.order_id.isin(bad_orders) |
               ((o.total_amount - expected).abs() > 0.050001) |
               (o.order_date < registration) | (o.return_date < o.order_date)).loc[tables["orders"].index],
               "Incomplete order, invalid dates or inconsistent total")
    if "order_items" in frames:
        remove("order_items", ~tables["order_items"].order_id.isin(tables["orders"].order_id),
               "Order unavailable or incomplete")

    dependencies = {"Missing customer_id reference", "Missing product_id reference",
                    "Missing promotion_id reference", "Waiting for order items"}
    waiting_orders = set()
    for name in ("orders", "order_items"):
        if name in failures:
            waiting_orders.update(frames[name].loc[failures[name].isin(dependencies), "order_id"])
    order_ids = set(frames["orders"].order_id) if "orders" in frames else set()
    recovered = 0
    waiting_counts = Counter()
    deferred = 0
    retired = []
    for name, reasons in failures.items():
        profiles[name]["rows"] = len(tables[name])
        previous = prior.get(name, {})
        for idx in tables[name].index:
            if idx in previous:
                recovered += 1
                retired.append(previous[idx])
        for index, reason in reasons[reasons.ne("")].items():
            wait = reason in dependencies
            if name in ("orders", "order_items"):
                oid = frames[name].at[index, "order_id"]
                if reason == "Order unavailable or incomplete":
                    wait = oid in waiting_orders or "orders" not in frames or oid not in order_ids
                elif reason == "Incomplete order, invalid dates or inconsistent total":
                    wait = oid in waiting_orders
            if wait:
                waiting_counts[name] += 1
            if index in previous:
                if not wait and persist:
                    conn.execute(Quarantine.__table__.update().where(
                        Quarantine.fingerprint == previous[index]).values(retryable=False, reason=reason))
                continue
            deferred += int(wait)
            payload = dict(batch=digest, table=name, row=int(index)+2,
                           values=json.loads(raw[name].loc[index].to_json()))
            if wait:
                row = frames[name].loc[index]
                payload["canonical"] = {k: (None if pd.isna(v) else str(v.date()) if isinstance(v, pd.Timestamp)
                                            else str(v)) for k, v in row.items()}
                if index in plans[name][1]:
                    payload["canonical"]["source_version"] = plans[name][1][index]
            hold(profiles[name]["source"], reason, payload)
            if persist:
                held[-1]["retryable"] = wait
    if persist:
        for start in range(0, len(retired), 1000):
            conn.execute(delete(Quarantine.__table__).where(
                Quarantine.fingerprint.in_(retired[start:start+1000])))
    inventory_audit = {}
    warnings = validate(tables, inventory_audit, source_label)
    if tables["inventory"].empty:
        warnings = []
    links = discover_links(tables)
    summary_tables = tables.copy()
    tables.update(context)
    if persist:
        for start in range(0, len(held), 500):
            group = held[start:start+500]
            known = set(conn.scalars(select(Quarantine.fingerprint).where(
                Quarantine.fingerprint.in_([x["fingerprint"] for x in group]))))
            new = [x for x in group if x["fingerprint"] not in known]
            if new:
                conn.execute(Quarantine.__table__.insert(), new)
    for name, learner in learners.items():
        profile = profiles[name]
        valid = not failures[name].loc[failures[name].index >= 0].ne("").any() and bool(
            (tables[name].index >= 0).any())
        drift[profile["source"]] = learner.record(profile["mapping"], profile["methods"], valid, persist, digest)
        if persist and profile["ignored"]:
            kept = tables[name].index
            learner.preserve(profile["ignored"], kept[kept >= 0], digest)
    totals = Counter()
    for name, (actions, _) in plans.items():
        delta = actions.loc[tables[name].index].value_counts().to_dict()
        totals.update(delta)
        profiles[name]["delta"] = delta
    return tables, summary_tables, dict(inventory_audit=inventory_audit, drift=drift, _plans=plans, updated=totals["update"],
        unchanged=totals["skip"] + totals["advance"] + totals["baseline"],
        new_rows=totals["insert"], _identity=(links_to_save, keys_to_save), identity_matches=dict(matches), profiles=profiles, warnings=warnings, resolved=changed,
        relationships=links, rows=sum(map(len, tables.values())), duplicates=duplicates,
        recovered=recovered, waiting=dict(waiting_counts), quarantined=sum(counts.values()) - deferred, reasons=dict(counts))
