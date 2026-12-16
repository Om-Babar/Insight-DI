from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.api.v1.endpoints.datasources import router
from app.models import Base
from app.db.session import get_db

def test_kit():
    engine=create_engine("postgresql+psycopg2://postgres@127.0.0.1/kit_test")
    Base.metadata.create_all(engine)
    app=FastAPI()
    app.include_router(router)
    def session():
        with Session(engine) as db:
            yield db
    app.dependency_overrides[get_db]=session
    client=TestClient(app)
    for folder in sorted(Path("/kit").glob("*/*")):
        files=[("files",(p.name,p.read_bytes())) for p in folder.iterdir()]
        result=client.post("/snapshot?commit=auto",files=files)
        assert result.status_code==200,result.text
        r=result.json()["data"]
        print(folder.name,*[r[k] for k in ("inserted","updated","unchanged","quarantined","recovered")],sum(r["waiting"].values()),r["summary"]["sales"],r["identity_matches"] or "",[(v["version"],v["changes"]) for v in r["drift"].values()] if folder.parent.name.startswith("06") else "",flush=True)
if __name__=="__main__": test_kit()
