"""Atomic snapshot imports. Preview and commit use the same input bytes."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.recovery import recover
from app.incremental import write_delta
from app.entity_resolution import save_links
from app.models import Base, UploadMetadata

router = APIRouter()
LOAD_ORDER = ("customers", "products", "promotions", "orders", "order_items",
              "inventory", "marketing", "competitors")


def sales_summary(tables):
    orders = tables["orders"]
    delivered = orders[orders.order_status == "Delivered"]
    if delivered.empty:
        return dict(orders=0, customers=0, sales=0, products=[])
    lines = tables["order_items"].merge(
        delivered[["order_id", "customer_id"]], on="order_id", validate="many_to_one"
    ).merge(tables["products"][["product_id", "product_name"]], on="product_id", validate="many_to_one")
    lines["sales"] = lines.quantity * lines.final_price
    products = lines.groupby(["product_id", "product_name"], as_index=False).agg(
        units=("quantity", "sum"), sales=("sales", "sum"), customers=("customer_id", "nunique"))
    return dict(orders=len(delivered), customers=delivered.customer_id.nunique(),
                sales=round(float(lines.sales.sum()), 2),
                products=products.nlargest(5, "sales").to_dict("records"))


def publish(db, tables, report, plans):
    # Use the existing typed tables and one transaction, including upload history.
    inserted = 0
    with db.begin_nested():
        conn = db.connection()
        for name in LOAD_ORDER:
            frame = tables[name]
            if frame.empty:
                continue
            added, updated = write_delta(conn, Base.metadata.tables[name], frame, plans[name])
            inserted += added
            if not added and not updated:
                continue
            profile = report["profiles"][name]
            source = profile["source"]
            db.add(UploadMetadata(
                filename=source, file_type=Path(source).suffix[1:],
                detected_type="SALES" if name == "orders" else name.upper(),
                detection_confidence=1, status="PROCESSED", row_count=added + updated,
                column_count=len(frame.columns), file_profile=profile,
                quality_report={"warnings": report["warnings"]},
            ))
    return inserted


@router.post("/snapshot")
def snapshot(files: list[UploadFile] = File(...), commit: str = "", source: str = "", db: Session = Depends(get_db)):
    source = source.strip()
    if len(source) > 100:
        raise HTTPException(422, "Source label exceeds 100 characters.")
    if not 1 <= len(files) <= 9:
        raise HTTPException(422, "Select up to eight business tables and optionally crosswalk.csv.")
    try:
        with TemporaryDirectory() as tmp:
            digest = hashlib.sha256()
            digest.update(source.encode() + b"\0")
            remaining = 80 * 1024**2
            for upload in sorted(files, key=lambda f: f.filename or ""):
                name = upload.filename or ""
                suffix = Path(name).suffix.lower()
                if (suffix not in {".csv", ".json", ".xlsx"} or len(name) > 255
                        or any(c in name for c in "/\\:") or name == "profile.json"):
                    raise ValueError("Use simple CSV, XLSX or JSON filenames.")
                path = Path(tmp) / name
                if path.exists():
                    raise ValueError("Filenames must be unique.")
                checksum = hashlib.sha256()
                with path.open("xb") as out:
                    while chunk := upload.file.read(1024**2):
                        remaining -= len(chunk)
                        if remaining < 0:
                            raise HTTPException(413, "Batch exceeds 80 MiB.")
                        out.write(chunk)
                        checksum.update(chunk)
                if suffix == ".xlsx":
                    with ZipFile(path) as book:
                        if sum(x.file_size for x in book.infolist()) > 128 * 1024**2:
                            raise ValueError("Workbook exceeds expanded size limit.")
                digest.update(name.encode() + b"\0" + checksum.digest())
            if commit and commit not in ("auto", digest.hexdigest()):
                raise HTTPException(409, "Files changed. Preview the batch again.")
            for attempt in range(3):
                try:
                    with db.begin():
                        if commit and db.get_bind().dialect.name == "postgresql":
                            from sqlalchemy import text
                            db.execute(text("SELECT pg_advisory_xact_lock(74622101)"))
                        tables, summary, report = recover(Path(tmp), db.connection(), digest.hexdigest(), bool(commit), source)
                        plans = report.pop("_plans")
                        identity = report.pop("_identity")
                        report["summary"] = sales_summary(summary)
                        report["digest"] = digest.hexdigest()
                        if commit:
                            report["inserted"] = publish(db, tables, report, plans)
                            save_links(db.connection(), tables, *identity)
                    return {"data": {**report, "committed": bool(commit)}}
                except SQLAlchemyError as exc:
                    code = getattr(getattr(exc, "orig", None), "pgcode", None)
                    if code not in ("40001", "40P01") or attempt == 2:
                        raise
                    import time
                    time.sleep(0.1 * 2 ** attempt)
    except (ValueError, BadZipFile) as exc:
        raise HTTPException(422, str(exc)) from exc
    except IntegrityError as exc:
        raise HTTPException(409, "Database conflict. No rows imported. Check existing IDs.") from exc
    except SQLAlchemyError as exc:
        raise HTTPException(500, "Database import failed. Transaction rolled back.") from exc
