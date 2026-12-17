from io import BytesIO
from unittest.mock import patch
from uuid import uuid4
import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker
from fastapi import UploadFile
from app import watch
from app.api.v1.endpoints.snapshot import snapshot
from app.db.session import engine
from app.models import Base
from app.product_match import compare
from types import SimpleNamespace


def test_meaning():
    product = SimpleNamespace(name="Sprint running shoes", term="running shoes", price=999, tolerance=25)
    result = compare(product, dict(product_title="Jogging sneakers", price=950))
    assert result["match"] == "Similar" and result["similarity"] > .6
    assert compare(product, dict(product_title="Pressure cooker", price=950)) is None
    product.name = product.term = "face wash"
    result = compare(product, dict(product_title="facial cleanser", price=899))
    assert result["reason"] == "Related meaning detected by MiniLM"


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="PostgreSQL watchlist")
def test_upload_discovery():
    with engine.connect() as conn, conn.begin() as tx:
        schema = "test_" + uuid4().hex
        conn.execute(text("CREATE SCHEMA " + schema))
        conn.execute(text("SET LOCAL search_path TO " + schema))
        Base.metadata.create_all(conn)
        watch.metadata.create_all(conn)
        for name in ["ci_watch", "ci_catalog", "ci_prices"]:
            conn.execute(text(f"CREATE TABLE {name} (LIKE public.{name} INCLUDING ALL)"))
        conn.execute(text("ALTER TABLE ci_watch ALTER COLUMN id DROP DEFAULT"))
        conn.execute(text("ALTER TABLE ci_watch ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY"))
        sessions = sessionmaker(bind=conn,join_transaction_mode="create_savepoint")
        def upload(commit):
            raw = b"product_id,product_name,category,brand,cost_price,selling_price,current_stock,reorder_level,rating\nPROD1001,Sprint Running Shoes,Sports,Sprint,500,999,50,10,4.4\nPROD1002,Track Running Shoes,Sports,Track,600,1099,30,5,4.0\n"
            with sessions() as db:
                return snapshot([UploadFile(filename="products.csv",file=BytesIO(raw))],commit,"",db)
        with patch.object(watch,"SessionLocal",sessions), patch.object(watch.ApifyClient,"is_configured",return_value=True), patch.object(watch.ApifyClient,"run_actor",return_value=(True,"ok",[dict(title="Jogging sneakers",price=950,url="https://www.amazon.in/dp/TEST")])) as actor:
            upload("")
            watch.tick()
            assert not actor.called
            assert upload("auto")["data"]["inserted"]==2
            watch.tick()
            assert actor.call_count==2
            with sessions() as db:
                rows=watch.listing(db)
                assert len(rows)==2 and all(p["offers"][0]["match"]=="Similar" for p in rows)
            upload("auto")
            watch.tick()
            assert actor.call_count==2
            assert conn.scalar(text("select count(*) from ci_watch where due is not null"))==0
        tx.rollback()

