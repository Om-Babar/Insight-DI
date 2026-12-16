"""Run only in a disposable isolated benchmark container with a fresh database."""
import time
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from app.api.v1.endpoints.datasources import router
from app.models import Base
from app.db.session import get_db

def run():
    engine = create_engine("postgresql+psycopg2://postgres@127.0.0.1/snapshot_test")
    with engine.begin() as conn:
        conn.execute(text("CREATE SCHEMA benchmark"))
    engine = create_engine(engine.url, connect_args={"options":"-csearch_path=benchmark"})
    Base.metadata.create_all(engine)
    app = FastAPI()
    app.include_router(router)
    def session():
        with Session(engine) as db:
            yield db
    app.dependency_overrides[get_db] = session
    client = TestClient(app)
    folder = Path(__file__).resolve().parents[2] / "Dataset/output/final"
    files = [("files",(p.name,p.read_bytes())) for p in folder.glob("*.csv")]
    for phase in ("initial", "repeat", "delta"):
        if phase == "delta":
            files = [("files",("marketing.csv", b"marketing_id,date,channel,spend,impressions,clicks,conversions\nDELTA001,2026-01-01,Search,10,100,10,1\n"))]
        start = time.perf_counter()
        response = client.post("/snapshot?commit=auto", files=files)
        assert response.status_code == 200, response.text[:300]
        data = response.json()["data"]
        print(phase, round(time.perf_counter()-start, 3), {k:data[k] for k in ("rows","inserted","unchanged","quarantined","waiting")},flush=True)
        assert data["inserted"] == {"initial":574609,"repeat":0,"delta":1}[phase]
if __name__ == "__main__":
    run()
