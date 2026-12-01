"""One-time cleanup script to wipe all demo/seeded records while preserving database schema.

Removes the seeded demo school ('TSH-YUN-051') and all test users, classes,
timetables, lessons, homeworks, grades, star wallets/transactions, exams,
spravkas, attendance logs, SOS alerts, secret reports, and notifications,
leaving all tables intact and ready for clean real-world onboarding.

Usage:
    python cleanup_demo.py
"""

from __future__ import annotations

import asyncio

from sqlalchemy import text

from app.db.base import Base
from app.db.session import engine, init_db
import app.models  # noqa: F401  Register all ORM tables


async def wipe_all_records_keep_schema() -> None:
    await init_db()
    table_names = [table.name for table in reversed(Base.metadata.sorted_tables)]

    async with engine.begin() as conn:
        dialect = conn.dialect.name
        if dialect == "postgresql":
            quoted = ", ".join(f'"{name}"' for name in table_names)
            await conn.execute(text(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE"))
            print(f"[cleanup] Truncated {len(table_names)} PostgreSQL tables (RESTART IDENTITY CASCADE).")
        else:
            for name in table_names:
                await conn.execute(text(f'DELETE FROM "{name}"'))
            print(f"[cleanup] Cleared {len(table_names)} SQLite tables.")

    # Verify zero rows remain while tables stay intact
    async with engine.connect() as conn:
        non_empty: list[tuple[str, int]] = []
        for name in table_names:
            count = int((await conn.execute(text(f'SELECT COUNT(*) FROM "{name}"'))).scalar_one())
            if count > 0:
                non_empty.append((name, count))
        if non_empty:
            raise RuntimeError(f"Some tables were not emptied: {non_empty}")
        print(f"[cleanup] Verified: all {len(table_names)} tables exist with 0 rows. Schema intact.")


async def _run() -> None:
    try:
        await wipe_all_records_keep_schema()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_run())
