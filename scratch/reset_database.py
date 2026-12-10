"""
Dynamic database reset script for scratch - reads DATABASE_URL directly from .env
"""
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import asyncio
from dotenv import load_dotenv
from sqlalchemy.engine.url import make_url
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

async def reset():
    env_path = PROJECT_ROOT / ".env"
    load_dotenv(dotenv_path=env_path, override=True)
    db_url = os.getenv("DATABASE_URL")
    url_obj = make_url(db_url)
    print(f"Target Database from .env: {url_obj.database} ({url_obj.host})", flush=True)

    engine = create_async_engine(db_url, echo=False)
    async with engine.connect() as conn:
        res = await conn.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE();"))
        tables = [r[0] for r in res.fetchall()]
        data_tables = [t for t in tables if t != "alembic_version"]

        await conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        for tbl in data_tables:
            await conn.execute(text(f"TRUNCATE TABLE `{tbl}`;"))
            await conn.execute(text(f"ALTER TABLE `{tbl}` AUTO_INCREMENT = 1;"))
            print(f"  [OK] Truncated {tbl} & reset AUTO_INCREMENT to 1", flush=True)
        await conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
        await conn.commit()

        if "scheduled_jobs" in tables:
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
            print("Default background scheduled jobs re-seeded (IDs 1-4).", flush=True)

        for tbl in tables:
            cnt = (await conn.execute(text(f"SELECT COUNT(*) FROM `{tbl}`;"))).scalar()
            print(f"Verification: {tbl} -> {cnt} rows", flush=True)

    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(reset())
