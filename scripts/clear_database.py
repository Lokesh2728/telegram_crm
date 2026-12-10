"""
Clear database script that dynamically reads DATABASE_URL from .env.
Discovers all tables in the database dynamically via information_schema,
truncates data tables, resets AUTO_INCREMENT to 1, and seeds default scheduled jobs.
"""

import os
import sys
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import asyncio
from dotenv import load_dotenv
from sqlalchemy.engine.url import make_url
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text
from datetime import datetime, timezone

def load_db_config():
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        raise FileNotFoundError(f".env file not found at {env_path}")
    
    load_dotenv(dotenv_path=env_path, override=True)
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("DATABASE_URL is not set in .env")
    
    url_obj = make_url(db_url)
    return db_url, url_obj

async def clear_database():
    db_url, url_obj = load_db_config()
    print("=" * 60)
    print(" DYNAMIC DATABASE RESET FROM .env")
    print("=" * 60)
    print(f"Target Database : {url_obj.database}")
    print(f"Target Host     : {url_obj.host or 'localhost'}:{url_obj.port or 3306}")
    print(f"Target User     : {url_obj.username}")
    print("=" * 60)

    engine = create_async_engine(db_url, echo=False)

    async with engine.connect() as conn:
        # Verify connected database
        current_db = (await conn.execute(text("SELECT DATABASE();"))).scalar()
        print(f"Confirmed connected to database: '{current_db}'", flush=True)

        # Dynamically discover all tables in this schema
        res = await conn.execute(
            text("SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE();")
        )
        tables = [r[0] for r in res.fetchall()]
        print(f"Discovered {len(tables)} tables: {tables}", flush=True)

        # Do not truncate alembic_version if present
        data_tables = [t for t in tables if t != "alembic_version"]

        # Disable foreign key checks for clean truncation
        await conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))

        # Truncate tables and reset AUTO_INCREMENT = 1
        for tbl in data_tables:
            try:
                await conn.execute(text(f"TRUNCATE TABLE `{tbl}`;"))
                await conn.execute(text(f"ALTER TABLE `{tbl}` AUTO_INCREMENT = 1;"))
                print(f"  [CLEARED] `{tbl}` -> TRUNCATED & AUTO_INCREMENT = 1", flush=True)
            except Exception as e:
                print(f"  [ERROR] Could not truncate `{tbl}`: {e}", flush=True)

        # Re-enable foreign key checks
        await conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
        await conn.commit()

        # If scheduled_jobs table exists, seed default background jobs
        if "scheduled_jobs" in tables:
            print("\nSeeding default scheduled jobs (IDs 1-4)...", flush=True)
            jobs = [
                ("sync_join_requests", "background_sync", 30),
                ("sync_channel_posts", "metrics_aggregation", 60),
                ("sync_meta_ads", "attribution_sync", 120),
                ("import_crm_contacts", "crm_pipeline_sync", 180),
            ]
            for j_id, (name, j_type, interval) in enumerate(jobs, 1):
                await conn.execute(
                    text("""
                        INSERT INTO scheduled_jobs (
                            id, job_name, job_type, interval_seconds, is_enabled,
                            status, total_runs, total_failures, created_at, updated_at
                        ) VALUES (
                            :id, :name, :type, :interval, 1,
                            'IDLE', 0, 0, NOW(), NOW()
                        )
                    """),
                    {"id": j_id, "name": name, "type": j_type, "interval": interval}
                )
            await conn.commit()
            print("  [OK] Default scheduled jobs re-seeded.", flush=True)

        # Verification report
        print("\n--- FINAL VERIFICATION ---")
        for tbl in tables:
            cnt = (await conn.execute(text(f"SELECT COUNT(*) FROM `{tbl}`;"))).scalar()
            print(f"  - `{tbl}`: {cnt} rows")

    await engine.dispose()
    print("\n[SUCCESS] Database dynamically cleared and reset to 1 successfully.")

if __name__ == "__main__":
    asyncio.run(clear_database())

