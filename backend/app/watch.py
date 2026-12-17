from datetime import datetime, timedelta
import csv
import io
import logging
from app.product_match import compare
from app.pricing import recommend
from app.competitive_analysis import analyze, movement
from threading import Event, Thread
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import text

from app.db.session import SessionLocal, get_db
from app.schemas.competitors import ScrapeRequest
from app.services.marketplace import IST, collect, collection_status, metadata
from app.services.competitor_service import ApifyClient

router = APIRouter()
Frequency = Literal["manual", "hourly", "6 hours", "weekend", "monthly"]


class Product(BaseModel):
    product_name: str = Field(min_length=1, max_length=150)
    price: float | None = Field(None, gt=0, allow_inf_nan=False)
    search_term: str = Field("", max_length=150)
    tolerance: int = Field(25, ge=1, le=100)


def next_due(now, frequency):
    if frequency == "manual":
        return None
    if frequency in ("hourly", "6 hours"):
        return now + timedelta(hours=1 if frequency == "hourly" else 6)
    morning = now.replace(hour=9, minute=0, second=0, microsecond=0)
    if frequency == "weekend":
        day = morning + timedelta(days=(5-now.weekday()) % 7)
        return day if day > now else day + timedelta(days=7)
    first = morning.replace(day=1)
    return first if first > now else (first + timedelta(days=32)).replace(day=1)


def add(db, products):
    if not products or len(products) > 5000:
        raise HTTPException(422, "Provide 1 to 5000 products.")
    for p in products:
        name = " ".join(p.product_name.split())
        if not name:
            raise HTTPException(422, "Product name required.")
        term = " ".join(p.search_term.lower().split()) or name.lower()
        db.execute(text("""INSERT INTO ci_watch(name,term,price,tolerance)
          VALUES(:name,:term,:price,:tol) ON CONFLICT(lower(name)) DO UPDATE SET
          term=excluded.term, price=excluded.price, tolerance=excluded.tolerance"""),
          dict(name=name, term=term, price=p.price, tol=p.tolerance))
    db.commit()
    return {"count": len(products)}


@router.post("/watch")
def manual(product: Product, db=Depends(get_db)):
    return add(db, [product])


@router.post("/watch/csv")
def upload(file: UploadFile, db=Depends(get_db)):
    raw = file.file.read(2000001)
    if len(raw) > 2000000:
        raise HTTPException(413, "CSV limit is 2 MB.")
    products = []
    try:
        for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True):
            r = {k.strip().lower().replace(" ", "_"): (v or "").strip() for k,v in row.items() if k}
            price = r.get("price") or r.get("selling_price") or ""
            products.append(Product(product_name=r.get("product_name") or r.get("name",""),
                search_term=r.get("search_term",""), price=price.replace(",", "").replace("\u20b9","").strip() or None,
                tolerance=r.get("tolerance") or 25))
    except (ValueError, csv.Error, ValidationError):
        raise HTTPException(422, f"Check product_name and price near row {len(products)+2}.")
    return add(db, products)


@router.post("/watch/catalog")
def catalog(db=Depends(get_db)):
    return reconcile(db, force=True)


def reconcile(db, force=False):
    """Consume committed product changes from any loader, once per product version."""
    db.execute(text("SELECT pg_advisory_xact_lock(7710352)"))
    known = {r.product_id:r for r in db.execute(text("SELECT * FROM ci_catalog"))}
    rows = db.execute(text("""SELECT product_id,product_name, selling_price, brand FROM products
        WHERE product_name IS NOT NULL ORDER BY product_id""")).all()
    items = []
    for r in rows:
        name = r.product_name.strip()
        brand = (r.brand or "").strip()
        term = name[len(brand):].strip() if name.lower().startswith(brand.lower()) else name
        if not name:
            continue
        label = f"{name} [{r.product_id}]"
        term = " ".join((term or name).lower().split())[:150]
        price = float(r.selling_price) if (r.selling_price or 0)>0 else None
        prior = known.pop(str(r.product_id), None)
        if not force and prior and (prior.name, prior.term, prior.price) == (label, term, price):
            continue
        if prior and prior.name != label:
            db.execute(text("UPDATE ci_watch SET name=:name WHERE name=:old"), dict(name=label, old=prior.name))
        items.append(dict(pid=str(r.product_id), name=label, term=term, price=price))
    for old in known.values():
        db.execute(text("DELETE FROM ci_watch WHERE name=:name"),dict(name=old.name))
        db.execute(text("DELETE FROM ci_catalog WHERE product_id=:pid"),dict(pid=old.product_id))
    if items:
        db.execute(text("""INSERT INTO ci_catalog(product_id,name,term,price) VALUES(:pid,:name,:term,:price)
          ON CONFLICT(product_id) DO UPDATE SET name=excluded.name,term=excluded.term,price=excluded.price"""),items)
        db.execute(text("""INSERT INTO ci_watch(name,term,price,tolerance) VALUES(:name,:term,:price,25)
          ON CONFLICT(lower(name)) DO UPDATE SET price=excluded.price,term=excluded.term"""),items)
        db.execute(text("""UPDATE ci_watch w SET due=now(),status='Queued'
            WHERE w.name=:name AND w.due IS NULL AND NOT EXISTS
            (SELECT 1 FROM ci_prices WHERE term=w.term AND observed>now()-interval '24 hours')"""),items)
    db.commit()
    return {"count":len(items)}


@router.post("/watch/{id}/schedule")
def schedule(id: int, frequency: Frequency, db=Depends(get_db)):
    db.execute(text("UPDATE ci_watch SET freq=:f, due=:d WHERE id=:id"),
        dict(f=frequency,d=next_due(datetime.now(IST),frequency),id=id))
    db.commit()
    return {"ok": True}


@router.delete("/watch/{id}")
def remove(id: int, db=Depends(get_db)):
    db.execute(text("DELETE FROM ci_watch WHERE id=:id"), dict(id=id))
    db.commit()


@router.post("/watch/{id}/check")
def manual_check(id: int, db=Depends(get_db)):
    return check(id, db, False)


def check(id, db, scheduled):
    term = db.scalar(text("SELECT term FROM ci_watch WHERE id=:id"),dict(id=id))
    if not term:
        raise HTTPException(404,"Product no longer tracked.")
    result = collect(db, ScrapeRequest(keywords=[term],max_results_per_keyword=5), ApifyClient, scheduled)
    return {"count":result.saved,"errors":[r.error for r in result.scrape_results if r.error]}


@router.get("/watch")
def listing(db=Depends(get_db), minimum: int = 20):
    if not 0 <= minimum <= 90:
        raise HTTPException(422, "Choose a margin between 0 and 90 percent.")
    groups = {}
    for r in db.execute(text("""SELECT * FROM (
      SELECT observed, term, details, lag(details) OVER(partition by term,platform,listing order by observed) old,
      row_number() OVER(partition by term,platform,listing order by observed desc) n,
      max(observed) OVER(partition by term,platform) latest FROM ci_prices
      WHERE term IN (SELECT term FROM ci_watch)) x WHERE n=1 AND observed=latest""")):
        groups.setdefault(r.term,[]).append(dict(r.details, **movement(r.details, r.old)))
    out = []
    for p in db.execute(text("""SELECT w.*, p.cost_price, p.current_stock FROM ci_watch w LEFT JOIN ci_catalog c ON c.name=w.name LEFT JOIN products p ON p.product_id=c.product_id ORDER BY w.id DESC""")):
        offers = [dict(i,**m) for i in groups.get(p.term,[]) if (m:=compare(p,i))]
        offers.sort(key=lambda i:(i["match"]!="Exact match",i["price_band"]=="Outside range",-(i["similarity"] or 0),abs(i["price"]-(p.price or 0))))
        pricing = {basis: recommend(p.price,p.cost_price,p.current_stock,offers,basis,minimum)
                   for basis in ("exact","similar")}
        out.append(dict(p._mapping,offers=offers,analysis=analyze(p.price,offers),pricing=pricing))
    out.sort(key=lambda p: (not any(o["price_band"]=="Within range" for o in p["offers"]), not p["offers"]))
    return out


def tick():
    with SessionLocal() as db:
        reconcile(db)
        if not ApifyClient.is_configured():
            return
        p = db.execute(text("SELECT * FROM ci_watch WHERE due<=now() ORDER BY due,id LIMIT 1 FOR UPDATE SKIP LOCKED")).first()
        if not p:
            return
        # Do not consume a scheduled slot when the rolling collection limit is full.
        if collection_status(db, scheduled=True)["retry_at"]:
            return
        due = db.execute(text("SELECT id,freq FROM ci_watch WHERE term=:term AND due<=now() FOR UPDATE"),dict(term=p.term)).all()
        for row in due:
            db.execute(text("UPDATE ci_watch SET due=:due WHERE id=:id"),dict(id=row.id,due=next_due(datetime.now(IST),row.freq)))
        db.commit()
        try:
            result = check(p.id,db,True)
            message = "; ".join(result["errors"]) or f"{result['count']} listings returned"
        except Exception as exc:
            db.rollback()
            if isinstance(exc, HTTPException) and exc.status_code == 429:
                db.execute(text("UPDATE ci_watch SET due=now()+interval '2 minutes' WHERE id=:id"),[dict(id=row.id) for row in due])
            message = exc.detail if isinstance(exc,HTTPException) else "Collection failed"
        db.execute(text("UPDATE ci_watch SET status=:msg WHERE term=:term"),dict(msg=message,term=p.term))
        db.commit()


@router.get("/collection-status")
def availability(db=Depends(get_db)):
    return collection_status(db)


def start(engine):
    stop = Event()
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            metadata.create_all(conn)
            conn.execute(text("ALTER TABLE marketplace_runs ADD COLUMN IF NOT EXISTS source text"))
            conn.execute(text("""CREATE TABLE IF NOT EXISTS ci_watch(id serial primary key,name text,term text,
                price float,tolerance int,freq text default 'manual',due timestamptz,status text)"""))
            conn.execute(text("""CREATE TABLE IF NOT EXISTS ci_catalog(
                product_id text primary key,name text,term text,price float)"""))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS watch_name ON ci_watch(lower(name))"))
            conn.execute(text("""CREATE TABLE IF NOT EXISTS ci_prices(term text,platform text,listing text,
                observed timestamptz,details jsonb,primary key(term,platform,listing,observed))"""))
        def loop():
            while not stop.wait(15):
                try:
                    tick()
                except Exception:
                    logging.exception("Watchlist check failed")
        Thread(target=loop,daemon=True).start()
    return stop
