"""Apify observations never enter the simulation or the forecasting inputs."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from time import monotonic
from urllib.parse import quote_plus

from fastapi import HTTPException
from sqlalchemy import Column, Date, String, JSON, MetaData, Table, select, text
from sqlalchemy.dialects.postgresql import insert
from pydantic import ValidationError

from app.config import settings
from app.schemas.competitors import FullScrapeResponse, ScrapeResponse

metadata = MetaData()
snapshots = Table(
    "marketplace_snapshots", metadata,
    Column("day", Date, primary_key=True),
    Column("platform", String, primary_key=True),
    Column("listing", String, primary_key=True),
    Column("keyword", String, nullable=False),
    Column("actor", String, nullable=False),
    Column("observed", String, nullable=False, index=True),
    Column("details", JSON, nullable=False),
)
runs = Table(
    "marketplace_runs", metadata,
    Column("source", String),
    Column("started", String, primary_key=True),
    Column("keyword", String, nullable=False),
    Column("platforms", JSON, nullable=False),
)
IST = timezone(timedelta(hours=5, minutes=30))
ACTORS = {"amazon": settings.APIFY_AMAZON_ACTOR_ID, "flipkart": settings.APIFY_FLIPKART_ACTOR_ID}


def recent(db):
    metadata.create_all(db.get_bind())
    rows = db.execute(select(snapshots).order_by(snapshots.c.observed.desc()).limit(100))
    return [dict(row.details, keyword=row.keyword, actor=row.actor) for row in rows]


def fetch(client, platform, term, limit):
    start = monotonic()
    payload = ({"categoryOrProductUrls": [{"url": "https://www.amazon.in/s?k=" + quote_plus(term)}],
                "maxItemsPerStartUrl": limit, "proxyCountry": "IN"} if platform == "amazon"
               else {"keyword": term, "results_wanted": limit})
    ok, msg, raw = client.run_actor(ACTORS[platform], payload, timeout_seconds=100)
    items = {}
    for row in raw[:limit]:
        try:
            item = client.normalize_item(row, platform)
            if item and item.product_url:
                items[item.listing_id or item.product_url] = item
        except (ValidationError, ValueError, TypeError, AttributeError):
            continue
    return ScrapeResponse(platform=platform, keyword_or_product=term, items_found=len(items),
                          results=list(items.values()), error=None if ok else msg,
                          scrape_duration_ms=int(1000 * (monotonic() - start)))


def save(db, batches):
    observed = datetime.now(timezone.utc)
    count = 0
    for batch in batches:
        for item in batch.results:
            key = sha256((item.listing_id or item.product_url.split("?")[0]).encode()).hexdigest()
            day = datetime.fromisoformat(item.scraped_at).astimezone(IST).date()
            values = dict(keyword=batch.keyword_or_product, actor=ACTORS[item.platform],
                          observed=item.scraped_at, details=item.model_dump())
            stmt = insert(snapshots).values(day=day, platform=item.platform, listing=key, **values)
            db.execute(stmt.on_conflict_do_update(index_elements=["day", "platform", "listing"],
                                                 set_=values, where=snapshots.c.observed <= item.scraped_at))
            db.execute(text("""INSERT INTO ci_prices(term,platform,listing,observed,details)
                VALUES(:term,:platform,:key,:ts,CAST(:details AS jsonb)) ON CONFLICT DO NOTHING"""),
                dict(term=batch.keyword_or_product.lower(),platform=item.platform,key=key,
                     ts=observed,details=item.model_dump_json()))
            count += 1
    db.commit()
    return count


def quota(entries, now, scheduled=False):
    day = timedelta(days=1)
    active = sorted((datetime.fromisoformat(t), source) for t, source in entries
                    if datetime.fromisoformat(t) > now-day)
    manual = [t for t, source in active if source == "manual"]
    available = now
    if active:
        available = max(available, active[-1][0]+timedelta(minutes=1))
    limit = 20 if scheduled else 24
    if len(active) >= limit:
        available = max(available, active[-limit][0]+day)
    if not scheduled and len(manual) >= 10:
        available = max(available, manual[-10]+day)
    return dict(total=len(active), manual=len(manual),
                retry_at=available.isoformat() if available > now else None)


def collection_status(db, scheduled=False):
    now = datetime.now(timezone.utc)
    entries = db.execute(select(runs.c.started, runs.c.source).where(
        runs.c.started > (now - timedelta(days=1)).isoformat())).all()
    return quota(entries, now, scheduled)


def collect(db, request, client, scheduled=False):
    if not client.is_configured():
        raise HTTPException(503, "Apify is not configured.")
    terms = [x.strip() for x in request.keywords or [] if x.strip()]
    for pid in request.product_ids or []:
        name = db.scalar(text("SELECT product_name FROM products WHERE product_id=:id"), {"id": pid})
        if not name:
            raise HTTPException(422, "Unknown catalog product.")
        terms.append(name)
    if len(terms) != 1 or len(terms[0]) > 150:
        raise HTTPException(422, "Enter one product or keyword per collection, up to 150 characters.")
    term = terms[0]
    platforms = list(dict.fromkeys(request.platforms))
    # Reserve the run before outbound requests, including failed attempts.
    db.execute(text("SELECT pg_advisory_xact_lock(7710351)"))
    metadata.create_all(db.connection())
    now = datetime.now(timezone.utc)
    retry = collection_status(db, scheduled)["retry_at"]
    if retry:
        when = datetime.fromisoformat(retry).astimezone(IST)
        raise HTTPException(429, f"Collection paused until {when:%d %b %Y, %H:%M:%S} IST.",
                            headers={"Retry-After": str(int((when-now).total_seconds())+1)})
    db.execute(runs.insert().values(started=now.isoformat(), keyword=term, platforms=platforms,
                                    source="scheduled" if scheduled else "manual"))
    db.commit()
    with ThreadPoolExecutor(max_workers=2) as pool:
        batches = list(pool.map(lambda p: fetch(client, p, term, min(request.max_results_per_keyword, 5)), platforms))
    count = save(db, batches)
    return FullScrapeResponse(total_items_scraped=count, saved=count, platforms_scraped=platforms,
                              scrape_results=batches, matched_to_catalog=0)

