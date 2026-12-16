#!/bin/bash
set -e

echo "=== InsightDI Backend Container Initializing ==="

# Wait for PostgreSQL
python - << 'EOF'
import os, time, sys
from sqlalchemy import create_engine, text

db_url = os.environ.get("DATABASE_URL", "postgresql+psycopg2://postgres:postgres@postgres:5432/insightdi")
print(f"Checking PostgreSQL availability at: {db_url}")

max_attempts = 30
for attempt in range(1, max_attempts + 1):
    try:
        engine = create_engine(db_url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print(f"Connected to PostgreSQL successfully on attempt {attempt}!")
        sys.exit(0)
    except Exception as exc:
        print(f"Attempt {attempt}/{max_attempts}: Database not ready yet ({exc}). Retrying in 2s...")
        time.sleep(2)

print("FATAL: Could not connect to PostgreSQL within allocated timeout.")
sys.exit(1)
EOF

# Ensure compatibility functions exist
python - << 'EOF'
import os
from sqlalchemy import create_engine, text

db_url = os.environ.get("DATABASE_URL", "postgresql+psycopg2://postgres:postgres@postgres:5432/insightdi")
engine = create_engine(db_url, pool_pre_ping=True)
try:
    with engine.begin() as conn:
        conn.execute(text("""
        CREATE OR REPLACE FUNCTION round(double precision, integer) 
        RETURNS numeric AS $$ 
            SELECT round($1::numeric, $2); 
        $$ LANGUAGE sql IMMUTABLE;
        """))
    print("PostgreSQL compatibility functions verified.")
except Exception as e:
    print(f"Warning: Could not create helper functions: {e}")
EOF

# Check if data exists; if not, auto-migrate from sqlite directly in Python
python - << 'EOF'
import os, sys
from sqlalchemy import create_engine, text
from scripts.migrate_sqlite_to_postgres import run_migration

db_url = os.environ.get("DATABASE_URL", "postgresql+psycopg2://postgres:postgres@postgres:5432/insightdi")
engine = create_engine(db_url, pool_pre_ping=True)

# An existing empty table can be intentional, for example during validation tests.
with engine.connect() as conn:
    needs_migration = conn.execute(text(
        "SELECT to_regclass('public.products') IS NULL"
    )).scalar_one()

if needs_migration:
    print("Database uninitialized. Triggering SQLite -> PostgreSQL migration...")
    run_migration()
else:
    print("Database schema exists. Skipping initial migration.")
EOF

echo "=== Starting InsightDI FastAPI Application ==="
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
