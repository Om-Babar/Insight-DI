"""Incremental row comparison and bounded transactional writes."""
import csv
from io import StringIO

import pandas as pd
from sqlalchemy import bindparam, select

from app.models.upload import SourceRevision

BATCH = 2000
FIXED = {
    "inventory": {"product_id", "date"},
    "marketing": {"channel", "date"},
    "competitors": {"product_id", "date", "competitor_name"},
}


def compare(conn, model, frame, source, errors, persist, pending_versions):
    name = model.name
    key = frame.columns[0]
    actions = pd.Series("insert", index=frame.index)
    versions = {}
    if name in FIXED and "source_version" in source:
        supplied = source["source_version"].astype("string").str.strip()
        valid = supplied.str.fullmatch(r"[1-9][0-9]{0,8}").fillna(False)
        errors.loc[supplied.index[~valid]] = "Invalid source_version"
        versions = supplied[valid].astype(int).to_dict()
    versions.update(pending_versions)
    for start in range(0, len(frame), BATCH):
        chunk = frame.iloc[start:start+BATCH]
        ids = chunk[key].dropna().tolist()
        query = select(model).where(model.c[key].in_(ids))
        current = conn.execute(query.with_for_update() if persist else query).mappings().all()
        if not current:
            continue
        existing = pd.DataFrame(current, columns=list(frame)).set_index(key)
        matched = chunk[chunk[key].isin(existing.index)]
        actions.loc[matched.index] = "skip"
        newer = pd.Series(False, index=matched.index)
        if versions:
            stored = dict(conn.execute(select(SourceRevision.record_id, SourceRevision.version).where(
                SourceRevision.entity == name, SourceRevision.record_id.in_(ids))).all())
            for idx, pk in matched[key].items():
                if idx not in versions:
                    continue
                if pk not in stored:
                    actions.at[idx] = "baseline"
                elif versions[idx] > stored[pk]:
                    newer.at[idx] = True
                    actions.at[idx] = "advance"
                elif versions[idx] < stored[pk]:
                    errors.at[idx] = "Stale source_version"
        for field in matched.columns[1:]:
            previous = matched[key].map(existing[field])
            if field == "date" or field.endswith("_date"):
                previous = pd.to_datetime(previous)
            same = matched[field].eq(previous).fillna(False) | (matched[field].isna() & previous.isna())
            editable = newer & (field not in FIXED.get(name, set()))
            actions.loc[matched.index[~same & editable]] = "update"
            conflict = matched.index[~same & ~editable & errors.loc[matched.index].eq("")]
            errors.loc[conflict] = f"Existing ID with different {field}"
    return actions, versions


def write_delta(conn, table, frame, plan):
    actions, versions = plan
    key = frame.columns[0]
    revision = SourceRevision.__table__
    actions = actions.loc[frame.index]
    for action in ("insert", "update", "baseline", "advance"):
        indices = actions.index[actions.eq(action)]
        for start in range(0, len(indices), BATCH):
            block = frame.loc[indices[start:start+BATCH]].copy()
            if "stockout_flag" in block:
                block["stockout_flag"] = block.stockout_flag.astype(bool)
            if action == "insert" and conn.dialect.driver == "psycopg2":
                # Only canonical identifiers, never user-supplied headers, enter SQL.
                stream = StringIO()
                block.to_csv(stream, index=False, header=False, lineterminator="\r\n",
                             date_format="%Y-%m-%d", quoting=csv.QUOTE_MINIMAL)
                stream.seek(0)
                columns = ",".join(block.columns)
                from sqlalchemy.exc import DBAPIError
                sql = f"COPY {table.name} ({columns}) FROM STDIN WITH CSV"
                try:
                    with conn.connection.driver_connection.cursor() as cursor:
                        cursor.copy_expert(sql, stream)
                except conn.dialect.dbapi.Error as exc:
                    raise DBAPIError.instance(sql, None, exc, conn.dialect.dbapi.Error) from exc
            elif action in ("insert", "update"):
                for col in block.select_dtypes(include=["datetime"]).columns:
                    block[col] = block[col].dt.date
                records = block.astype(object).where(block.notna(), None).to_dict("records")
                if action == "insert":
                    conn.execute(table.insert(), records)
                else:
                    stmt = table.update().where(table.c[key] == bindparam("_pk"))
                    for row in records:
                        row["_pk"] = row.pop(key)
                    conn.execute(stmt, records)
            checkpoints = [dict(entity=table.name, record_id=pk, version=versions[idx])
                           for idx, pk in block[key].items() if idx in versions]
            if checkpoints:
                if action in ("insert", "baseline"):
                    conn.execute(revision.insert(), checkpoints)
                else:
                    stmt = revision.update().where(revision.c.entity == table.name,
                        revision.c.record_id == bindparam("_pk")).values(version=bindparam("_version"))
                    conn.execute(stmt, [dict(_pk=x["record_id"], _version=x["version"]) for x in checkpoints])
    return int(actions.eq("insert").sum()), int(actions.eq("update").sum())
