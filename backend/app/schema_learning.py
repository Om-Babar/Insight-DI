"""Source-scoped schema history. All writes use the import transaction."""
import hashlib
import json

import pandas as pd
from sqlalchemy import select

from app.models import Base
from app.models.upload import ExtraFields, MappingEvidence, SchemaVersion
from app.schema_matcher import BLOCK, compatible
from app.source_schema import normalize


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def kind(series):
    sample = series.head(256).dropna().astype("string").str.strip()
    sample = sample[sample.ne("")]
    if sample.empty:
        return "empty"
    formats = [
        ("ISO date", r"\d{4}-\d{1,2}-\d{1,2}(?: .*)?"),
        ("day-first date", r"\d{1,2}[-/]\d{1,2}[-/]\d{2,4}"),
        ("INR", r"(?:INR|₹)\s*[\d.]+"),
        ("percentage", r"[\d.]+%"),
        ("number", r"[+-]?\d+(?:\.\d+)?"),
    ]
    for label, pattern in formats:
        if sample.str.fullmatch(pattern).all():
            return label
    return "text"


class Learning:
    def __init__(self, conn, source, data, numbers):
        self.conn, self.source, self.data, self.numbers = conn, source, data, numbers
        self.entity = None
        self.attempts = {}
        self.incompatible = set()
        self.evidence = {}
        self.fields = {c: kind(data[c]) for c in data if isinstance(c, str)}
        self.history = {}

    def lookup(self, entity):
        self.entity = entity
        self.attempts.clear()
        self.incompatible.clear()
        table = SchemaVersion.__table__
        previous = self.conn.execute(select(table).where(
            table.c.source == self.source, table.c.entity == entity
        ).order_by(table.c.version.desc()).limit(1)).mappings().first()
        self.history = previous or {}
        memory = MappingEvidence.__table__
        self.evidence = {row.header: row for row in self.conn.execute(select(memory).where(
            memory.c.source == self.source, memory.c.entity == entity)).mappings()}

    def augment(self, entity, fields, required, mapping, methods):
        self.lookup(entity)
        for col in self.fields:
            if col in mapping and methods[col] in ("canonical", "alias"):
                continue
            saved = self.evidence.get(normalize(col))
            if not saved:
                continue
            target = saved.target
            self.attempts[col] = target
            if not compatible(self.data[col], target, self.numbers):
                self.incompatible.add(col)
            if saved.failures or col in self.incompatible:
                mapping.pop(col, None)
                methods.pop(col, None)
                continue
            if col in mapping and mapping[col] != target:
                raise ValueError("Ambiguous historical mapping")
            mapping[col], methods[col] = target, "learned"
        missing = required.difference(mapping.values())
        unknown = [c for c in self.fields if c not in mapping and c != "source_version"]
        if len(missing) != 1 or len(unknown) != 1 or not self.history:
            return
        field, col = next(iter(missing)), unknown[0]
        if (not normalize(col) or normalize(col) in BLOCK or field.endswith("_id")
                or (col in self.attempts and self.attempts[col] != field)
                or not compatible(self.data[col], field, self.numbers)):
            return
        # Require a stable primary key, at least three independent nonconstant
        # reference values, and exact agreement across every sampled overlap.
        pk = fields[0]
        source_key = next((c for c in mapping if mapping[c] == pk), None)
        if not source_key:
            return
        sample = self.data[[source_key, col]].head(256).drop_duplicates(source_key)
        model = Base.metadata.tables[entity]
        reference = dict(self.conn.execute(select(model.c[pk], model.c[field]).where(
            model.c[pk].in_(sample[source_key].astype(str).tolist()))).all())
        if len(set(reference.values()) - {None}) < 3:
            return
        for key, value in sample.itertuples(index=False, name=None):
            if str(key) not in reference:
                continue
            expected = reference[str(key)]
            if field in self.numbers:
                value = pd.to_numeric(str(value).strip(), errors="coerce")
            else:
                value, expected = str(value).strip(), str(expected)
            if value != expected:
                return
        mapping[col], methods[col] = field, "verified overlap"

    def describe(self, mapping):
        old = self.history.get("signature", {})
        types = old.get("fields", {})
        previous = {v: k for k, v in old.get("mapping", {}).items()}
        changes = []
        if old:
            for key in sorted(self.fields.keys() - types.keys()):
                before = previous.get(mapping.get(key))
                changes.append(f"Renamed {before} to {key}" if before else f"Added {key}")
            for key in sorted(types.keys() - self.fields.keys()):
                if old["mapping"].get(key) not in mapping.values():
                    changes.append(f"Removed {key}")
            for key, value in self.fields.items():
                before = previous.get(mapping.get(key), key)
                if before in types and types[before] != value:
                    changes.append(f"{key} changed from {types[before]} to {value}")
        signature = dict(fields=self.fields, mapping=mapping)
        token = fingerprint(signature)
        version = self.history.get("version", 0) + int(token != self.history.get("fingerprint"))
        return dict(source=self.source, version=version, fingerprint=token, changes=changes,
                    signature=signature)

    def record(self, mapping, methods, valid, persist, digest):
        details = self.describe(mapping)
        signature = details.pop("signature")
        details["accepted"] = bool(valid and persist)
        details["confidence"] = {}
        if not self.entity:
            return details
        if valid and persist and details["fingerprint"] != self.history.get("fingerprint"):
            self.conn.execute(SchemaVersion.__table__.insert().values(
                source=self.source, entity=self.entity, version=details["version"],
                signature=signature, fingerprint=details["fingerprint"], changes={"events": details["changes"]}))
        memory = MappingEvidence.__table__
        for col, target in {**self.attempts, **mapping}.items():
            if not valid and col not in self.incompatible:
                continue
            header = normalize(col)
            if not header or len(header) > 255 or methods.get(col) in ("canonical", "alias"):
                continue
            saved = self.evidence.get(header)
            good = saved.successes if saved else 0
            bad = saved.failures if saved else 0
            if (not saved or saved.last_digest != digest) and (valid or saved):
                if valid and methods.get(col) == "verified overlap":
                    bad = 0
                good += int(valid)
                bad += int(not valid)
                if persist:
                    params = dict(successes=good, failures=bad, last_digest=digest)
                    if saved:
                        self.conn.execute(memory.update().where(memory.c.source == self.source,
                            memory.c.entity == self.entity, memory.c.header == header).values(**params))
                    else:
                        self.conn.execute(memory.insert().values(source=self.source, entity=self.entity,
                            header=header, target=target, **params))
            details["confidence"][col] = round((good + 1) / (good + bad + 2), 3)
        return details

    def preserve(self, columns, indices, digest):
        if not columns or not len(indices):
            return
        table = ExtraFields.__table__
        for start in range(0, len(indices), 1000):
            token = fingerprint([self.source, self.entity, digest, start])
            if self.conn.scalar(select(table.c.fingerprint).where(table.c.fingerprint == token)):
                continue
            data = self.data.loc[indices[start:start+1000], columns]
            self.conn.execute(table.insert().values(fingerprint=token, source=self.source,
                entity=self.entity, payload=dict(batch=digest, values=json.loads(data.to_json(orient="index")))))
