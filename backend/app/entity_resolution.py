"""Conservative linkage for a single business with stable external IDs."""
from collections import Counter, defaultdict
from difflib import SequenceMatcher
import hashlib
import hmac
import re
import unicodedata

from sqlalchemy import select

from app.config import settings
from app.models import Base
from app.models.upload import EntityAlias, IdentityKey
from app.source_schema import normalize


def words(value):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", str(value)).casefold()))


def contact_token(row):
    email = str(row.get("email", "")).strip().casefold()
    phone = re.sub(r"[ ()-]", "", str(row.get("phone", "")).strip())
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return None
    if not re.fullmatch(r"\+?[1-9]\d{9,14}", phone) or len(set(phone)) < 4:
        return None
    return hmac.new(settings.SECRET_KEY.encode(), f"{email}|{phone}".encode(), hashlib.sha256).hexdigest()


def product_block(row):
    return (words(row["brand"]), words(row["category"]), row["cost_price"], row["selling_price"])


def similarity(a, b):
    if a == b:
        return 1.0
    if min(len(a), len(b)) < 12:
        return 0.0
    # Different model numbers, sizes and short variant codes veto fuzzy matches.
    def protected(text):
        return [w for w in text.split() if len(w) <= 4 or any(c.isdigit() for c in w)]
    if protected(a) != protected(b) or len(a.split()) != len(b.split()):
        return 0.0
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def resolve_entities(conn, frames, raw, failures, profiles):
    aliases = defaultdict(dict)
    counts = Counter()
    new_links, new_keys = [], []
    keys = dict(conn.execute(select(IdentityKey.token, IdentityKey.customer_id)).all())
    identified = {pk: token for token, pk in keys.items()}
    existing = {name: {} for name in ("customers", "products")}
    for name in existing:
        if name in frames:
            table = Base.metadata.tables[name]
            existing[name] = {r[table.primary_key.columns.keys()[0]]: r
                              for r in conn.execute(select(table)).mappings()}
    for row in conn.execute(select(EntityAlias.__table__)).mappings():
        aliases[row.entity][row.external_id] = row.canonical_id

    for name, key in (("customers", "customer_id"), ("products", "product_id")):
        if name not in frames:
            continue
        frame = frames[name]
        known = existing[name]
        blocks = defaultdict(list)
        contacts = {}
        if name == "products":
            for pk, product in known.items():
                blocks[product_block(product)].append((pk, words(product["product_name"])))
        else:
            fields = {}
            for label, choices in {"email": {"email", "emailaddress", "customeremail"},
                                   "phone": {"phone", "mobile", "phonenumber", "mobilenumber"}}.items():
                matches = [c for c in raw[name] if normalize(c) in choices]
                if len(matches) == 1:
                    fields[matches[0]] = label
            if len(fields) == 2:
                contacts = raw[name][list(fields)].rename(columns=fields).to_dict("index")
                profiles[name]["identity_fields"] = list(fields)
                profiles[name]["ignored"] = [c for c in profiles[name]["ignored"] if c not in fields]

        skip = []
        # Existing IDs take priority over new aliases within a delivery.
        for idx, row in sorted(zip(frame.index, frame.to_dict("records")),
                               key=lambda pair: pair[1][key] not in known):
            if failures[name].at[idx]:
                continue
            pk = row[key]
            target = aliases[name].get(pk, pk)
            method = "saved alias"
            token = contact_token(contacts[idx]) if idx in contacts else None
            if token and target in identified and identified[target] != token:
                failures[name].at[idx] = "Conflicting contact evidence"
                continue
            if token and token in keys:
                if (pk in known or target != pk) and target != keys[token]:
                    failures[name].at[idx] = "Conflicting customer identity"
                    continue
                target, method = keys[token], "email and phone"
            if name == "products" and target == pk and pk not in known:
                candidates = blocks[product_block(row)]
                label = words(row["product_name"])
                ranked = sorted(((similarity(label, other), candidate) for candidate, other in candidates),
                                reverse=True)
                if ranked and ranked[0][0] >= 0.96:
                    if len(ranked) > 1 and ranked[0][0] - ranked[1][0] < 0.08:
                        failures[name].at[idx] = "Ambiguous product identity"
                        continue
                    target = ranked[0][1]
                    method = "product attributes" if ranked[0][0] == 1 else "product spelling"
            if target != pk:
                master = known.get(target)
                if master is None or pk in known:
                    failures[name].at[idx] = "Conflicting external ID"
                    continue
                def agrees(field, value):
                    old = master[field]
                    if field == "product_name":
                        return similarity(words(old), words(value)) >= 0.96
                    if field == "registration_date":
                        return str(old)[:10] == str(value)[:10]
                    return old == value
                if any(not agrees(f, v) for f, v in row.items() if f != key):
                    failures[name].at[idx] = "Conflicting entity attributes"
                    continue
                if pk not in aliases[name]:
                    new_links.append(dict(entity=name, external_id=pk, canonical_id=target, method=method))
                aliases[name][pk] = target
                counts[method] += 1
                skip.append(idx)
            elif pk not in known:
                known[pk] = row
                if name == "products":
                    blocks[product_block(row)].append((pk, words(row["product_name"])))
            if token and token not in keys:
                identified[target] = token
                keys[token] = target
                new_keys.append(dict(token=token, customer_id=target, source=pk))
        frames[name] = frame.drop(skip)
        failures[name] = failures[name].drop(skip)
        profiles[name]["linked"] = len(skip)
    return aliases, counts, new_links, new_keys


def save_links(conn, tables, links, keys):
    for entity, field in (("products", "product_id"), ("customers", "customer_id")):
        valid = set(tables[entity][field])
        model = Base.metadata.tables[entity]
        targets = {r["canonical_id"] for r in links if r["entity"] == entity}
        if entity == "customers":
            targets.update(k["customer_id"] for k in keys)
        if targets:
            valid.update(conn.scalars(select(model.c[field]).where(model.c[field].in_(list(targets)))))
        records = [r for r in links if r["entity"] == entity and r["canonical_id"] in valid]
        if records:
            conn.execute(EntityAlias.__table__.insert(), records)
        if entity == "customers":
            accepted_ids = set(tables["customers"].customer_id)
            accepted = [dict(token=k["token"], customer_id=k["customer_id"]) for k in keys
                        if k["source"] in accepted_ids]
            if accepted:
                conn.execute(IdentityKey.__table__.insert(), accepted)
