"""Run with a disposable database only. Never uses the app database for writes."""
import os
from pathlib import Path
from io import BytesIO

import pandas as pd
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.v1.endpoints.datasources import router
from app.db.session import get_db
from app.models import Base


def test_batch():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    if os.getenv("SNAPSHOT_TEST_PG") == "isolated":
        engine = create_engine("postgresql+psycopg2://postgres@127.0.0.1/snapshot_test")
    Base.metadata.create_all(engine)
    app = FastAPI()
    app.include_router(router)

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = session
    client = TestClient(app)
    folder = Path(__file__).resolve().parents[2] / "Dataset/output/prototype"
    files = []
    for path in folder.glob("*.csv"):
        if path.stem == "promotions":
            book = BytesIO()
            pd.read_csv(path).to_excel(book, index=False)
            files.append(("files", ("promos.xlsx", book.getvalue())))
        else:
            files.append(("files", (path.name, path.read_bytes())))
    preview = client.post("/snapshot", files=files)
    assert preview.status_code == 200, preview.text
    report = preview.json()["data"]
    assert report["rows"] == 35356 and len(report["relationships"]) == 6
    assert client.post("/snapshot?commit=wrong", files=files).status_code == 409
    url = "/snapshot?commit=" + report["digest"]
    # Force a violation on the last table after seven inserts.
    with engine.begin() as conn:
        conn.execute(text("CREATE UNIQUE INDEX test_conflict ON competitors (product_id)"))
    failed = client.post(url, files=files)
    assert failed.status_code == 409, failed.text
    with engine.begin() as conn:
        assert not conn.scalar(text("SELECT count(*) FROM customers"))
        assert not conn.scalar(text("SELECT count(*) FROM upload_metadata"))
        conn.execute(text("DROP INDEX test_conflict"))
    result = client.post(url, files=files)
    assert result.status_code == 200, result.text
    assert len(client.get("/history").json()["data"]) == 8
    assert result.json()["data"]["inserted"] == 35356
    assert result.json()["data"]["summary"]["products"]
    assert client.post(url, files=files).json()["data"]["inserted"] == 0
    assert len(client.get("/history").json()["data"]) == 8
    with engine.begin() as conn:
        conn.execute(text("UPDATE products SET selling_price = selling_price + 1"))
    conflict = client.post(url, files=files)
    assert conflict.status_code == 200, conflict.text
    assert conflict.json()["data"]["quarantined"] >= 50
    assert conflict.json()["data"]["inserted"] == 0


def test_mixed_recovery():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    app = FastAPI()
    app.include_router(router)

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = session
    client = TestClient(app)
    folder = Path(__file__).resolve().parents[2] / "Dataset/output/prototype"

    def run(files):
        response = client.post("/snapshot", files=files)
        assert response.status_code == 200, response.text
        digest = response.json()["data"]["digest"]
        result = client.post("/snapshot?commit=" + digest, files=files)
        assert result.status_code == 200, result.text
        return result.json()["data"]

    customers = pd.read_csv(folder / "customers.csv", dtype=str).head(3)
    customers.loc[2, "registration_date"] = "32-12-2026"
    customers.loc[3] = customers.iloc[0]
    files = [("files", ("customers.csv", customers.to_csv(index=False).encode()))]
    result = run(files)
    assert (result["inserted"], result["duplicates"], result["quarantined"]) == (2, 1, 1)
    assert run(files)["inserted"] == 0
    with engine.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM integration_quarantine")) == 1

    sample = pd.read_csv(folder / "inventory.csv").head(1).assign(source_version=1)
    held = run([("files", ("inventory.csv", sample.to_csv(index=False).encode()))])
    assert held["waiting"] == {"inventory": 1} and held["inserted"] == 0
    fixed = run([("files", ("products.csv", (folder / "products.csv").read_bytes()))])
    assert fixed["recovered"] == 1
    sample["source_version"] = 2
    sample["opening_stock"] += 1
    sample["closing_stock"] += 1
    assert run([("files", ("inventory.csv", sample.to_csv(index=False).encode()))])["updated"] == 1
    sample["source_version"] = 3
    sample["opening_stock"] -= 1
    sample["closing_stock"] -= 1
    assert run([("files", ("inventory.csv", sample.to_csv(index=False).encode()))])["updated"] == 1
    batch = []
    for path in folder.glob("*.csv"):
        content = path.read_bytes()
        if path.stem == "order_items":
            items = pd.read_csv(path)
            bad = items.loc[0, "order_id"]
            items.loc[0, "quantity"] = -3
            content = items.to_csv(index=False).encode()
        batch.append(("files", (path.name, content)))
    result = run(batch)
    assert result["quarantined"] >= 2
    with engine.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM orders")) == 999
        assert not c.scalar(text("SELECT count(*) FROM order_items WHERE order_id=:id"), dict(id=bad))
    assert run([("files", ("unknown.csv", b"a,b\n1,2"))])["quarantined"] == 1


def test_split_orders():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    app = FastAPI()
    app.include_router(router)

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = session
    client = TestClient(app)
    folder = Path(__file__).resolve().parents[2] / "Dataset/output/prototype"

    def send(name, df):
        files = [("files", (name+".csv", df.to_csv(index=False).encode()))]
        response = client.post("/snapshot", files=files)
        assert response.status_code == 200, response.text
        result = client.post("/snapshot?commit="+response.json()["data"]["digest"], files=files)
        assert result.status_code == 200, result.text
        return result.json()["data"]

    frames = {p.stem:pd.read_csv(p, dtype=str, keep_default_na=False) for p in folder.glob("*.csv")}
    orders = frames["orders"].query("promotion_id == ''").head(3)
    lines = frames["order_items"]
    lines = lines[lines.order_id.isin(orders.order_id)]
    send("customers", frames["customers"])
    send("products", frames["products"])
    result = send("orders", orders.iloc[:2])
    assert result["waiting"]["orders"] == 2
    assert send("orders", orders.iloc[:2])["inserted"] == 0
    result = send("items", lines[lines.order_id != orders.order_id.iloc[1]])
    assert result["recovered"] == 1
    assert result["waiting"]["orders"] == 1
    result = send("orders", orders.iloc[2:])
    assert result["recovered"] > 0
    result = send("items", lines[lines.order_id == orders.order_id.iloc[1]])
    assert not result["waiting"]
    with engine.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM orders")) == 3
        assert c.scalar(text("SELECT count(*) FROM order_items")) == len(lines)
        assert not c.scalar(text("SELECT count(*) FROM integration_quarantine"))


def test_reverse_partial_snapshot():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    if os.getenv("SNAPSHOT_TEST_PG") == "isolated":
        engine = create_engine("postgresql+psycopg2://postgres@127.0.0.1/snapshot_test")
        with engine.begin() as conn:
            conn.execute(text("CREATE SCHEMA partial_test"))
        engine = create_engine("postgresql+psycopg2://postgres@127.0.0.1/snapshot_test",
                               connect_args={"options": "-csearch_path=partial_test"})
    Base.metadata.create_all(engine)
    app = FastAPI()
    app.include_router(router)

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = session
    client = TestClient(app)
    folder = Path(__file__).resolve().parents[2] / "Dataset/output/prototype"
    for name in ("order_items", "orders", "promotions", "marketing", "customers", "products"):
        files = [("files", (name+".csv", (folder / (name+".csv")).read_bytes()))]
        preview = client.post("/snapshot", files=files).json()["data"]
        result = client.post("/snapshot?commit="+preview["digest"], files=files).json()["data"]
        assert not result["quarantined"], result["reasons"]
    assert not result["waiting"]
    with engine.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM orders")) == 1000
        assert c.scalar(text("SELECT count(*) FROM order_items")) == 1617


def test_identity_resolution():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    if os.getenv("SNAPSHOT_TEST_PG") == "isolated":
        engine = create_engine("postgresql+psycopg2://postgres@127.0.0.1/snapshot_test")
        with engine.begin() as conn:
            conn.execute(text("CREATE SCHEMA identity_test"))
        engine = create_engine("postgresql+psycopg2://postgres@127.0.0.1/snapshot_test",
                               connect_args={"options": "-csearch_path=identity_test"})
    Base.metadata.create_all(engine)
    app = FastAPI()
    app.include_router(router)

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = session
    client = TestClient(app)
    folder = Path(__file__).resolve().parents[2] / "Dataset/output/prototype"

    def run(commit=True, **frames):
        files = [("files", (name+".csv", frame.to_csv(index=False).encode())) for name, frame in frames.items()]
        preview = client.post("/snapshot", files=files).json()["data"]
        assert "_identity" not in preview
        if not commit:
            return preview
        result = client.post("/snapshot?commit="+preview["digest"], files=files)
        assert result.status_code == 200, result.text
        return result.json()["data"]

    customer = pd.read_csv(folder/"customers.csv").head(1).assign(
        email="test@example.org", phone="+91 98765 43210")
    product = pd.read_csv(folder/"products.csv").head(1).assign(
        product_name="Professional Wireless Headphones 200")
    assert run(customers=customer, products=product)["inserted"] == 2
    external = customer.assign(customer_id="BUYER5", email="TEST@example.org", phone="+919876543210")
    item = product.assign(product_id="SHOP7", product_name="Professional Wireless Headphnes 200")
    result = run(False, customers=external, products=item)
    assert result["identity_matches"]["product spelling"] == 1
    assert result["identity_matches"]["email and phone"] == 1
    with engine.connect() as c:
        assert not c.scalar(text("SELECT count(*) FROM integration_entity_aliases"))
    assert run(customers=external, products=item)["inserted"] == 0
    assert run(customers=external, products=item)["inserted"] == 0
    inventory = pd.read_csv(folder/"inventory.csv").head(1).assign(product_id="SHOP7")
    assert run(inventory=inventory)["inserted"] == 1
    with engine.connect() as c:
        assert c.scalar(text("SELECT product_id FROM inventory")) == product.product_id.iloc[0]
    assert run(customers=external.assign(phone="+919877777777"))["quarantined"] == 1
    assert run(customers=external.assign(customer_id="BUYER6",phone="+919877777777"))["inserted"] == 1
    assert run(products=item.assign(product_id="SHOP8",product_name="Professional Wireless Headphones 201"))["inserted"] == 1
    assert run(customers=customer.drop(columns=["email","phone"]).assign(customer_id="OTHER"))["inserted"] == 1
    assert run(products=item.assign(selling_price=999999))["quarantined"] == 1

    marketing = pd.read_csv(folder/"marketing.csv").head(2).assign(source_version=1)
    assert run(marketing=marketing)["inserted"] == 2
    assert run(marketing=marketing)["unchanged"] == 2
    marketing.loc[0, "spend"] = 8765
    assert run(marketing=marketing)["quarantined"] == 1
    marketing["source_version"] = 2
    result = run(marketing=marketing)
    assert (result["inserted"], result["updated"], result["unchanged"]) == (0, 1, 1)
    assert run(marketing=marketing.assign(source_version=1))["quarantined"] == 2
    assert run(marketing=marketing.assign(source_version=3, channel="Other"))["quarantined"] == 2
    with engine.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM marketing")) == 2
        assert c.scalar(text("SELECT spend FROM marketing ORDER BY marketing_id LIMIT 1")) == 8765


def test_learning_and_drift():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    if os.getenv("SNAPSHOT_TEST_PG") == "isolated":
        engine = create_engine("postgresql+psycopg2://postgres@127.0.0.1/snapshot_test")
        with engine.begin() as conn:
            conn.execute(text("CREATE SCHEMA learning_test"))
        engine = create_engine("postgresql+psycopg2://postgres@127.0.0.1/snapshot_test",
                               connect_args={"options":"-csearch_path=learning_test"})
    Base.metadata.create_all(engine)
    app = FastAPI()
    app.include_router(router)

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = session
    client = TestClient(app)

    def run(frame, label="shop", commit=True):
        files = [("files", ("ads.csv", frame.to_csv(index=False).encode()))]
        resp = client.post("/snapshot", params={"source":label, "commit":"auto" if commit else ""}, files=files)
        assert resp.status_code == 200, resp.text
        return resp.json()["data"]

    folder = Path(__file__).resolve().parents[2] / "Dataset/output/prototype"
    data = pd.read_csv(folder/"marketing.csv").head(8)
    assert run(data[:3])["drift"]["ads.csv"]["version"] == 1
    renamed = data.rename(columns={"spend":"BudgetDraw"})
    assert run(renamed[:3], commit=False)["profiles"]["marketing"]["methods"]["BudgetDraw"] == "verified overlap"
    assert run(renamed[3:4], commit=False)["quarantined"] == 1
    result = run(renamed[:3])
    assert result["drift"]["ads.csv"]["version"] == 2
    assert "Renamed spend to BudgetDraw" in result["drift"]["ads.csv"]["changes"]
    assert run(renamed[3:4], label="other")["quarantined"] == 1
    changed = renamed[3:5].assign(region_code="West")
    changed["BudgetDraw"] = "INR " + changed.BudgetDraw.astype(str)
    result = run(changed)
    assert result["profiles"]["marketing"]["methods"]["BudgetDraw"] == "learned"
    assert result["inserted"] == 2
    assert len(result["drift"]["ads.csv"]["changes"]) == 2
    assert run(changed)["drift"]["ads.csv"]["version"] == 3
    assert run(renamed[5:6].assign(BudgetDraw="unknown"))["quarantined"] == 1
    assert run(renamed[6:7])["quarantined"] == 1
    with engine.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM integration_schema_versions")) == 3
        assert c.scalar(text("SELECT count(*) FROM integration_extra_fields")) == 1
        assert c.scalar(text("SELECT count(*) FROM marketing")) == 5
    restored = run(renamed[:3])
    assert restored["profiles"]["marketing"]["methods"]["BudgetDraw"] == "verified overlap"
    assert run(renamed[6:7])["inserted"] == 1
    missing = run(renamed[7:].drop(columns=["clicks"]))
    assert missing["quarantined"] == 1
    assert "Removed clicks" in missing["drift"]["ads.csv"]["changes"]
    assert run(renamed[7:])["inserted"] == 1
