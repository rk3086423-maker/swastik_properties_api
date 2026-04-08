#!/usr/bin/env python3
"""
Copy data from Prisma SQLite (dev.db) into the FastAPI PostgreSQL database.

Usage (from swastik_property_api, venv active):
  set DATABASE_URL=postgresql+asyncpg://...   # same as API .env
  python scripts/migrate_sqlite_to_postgres.py
  python scripts/migrate_sqlite_to_postgres.py --sqlite D:\\roshan\\swastik_property\\prisma\\dev.db
  python scripts/migrate_sqlite_to_postgres.py --truncate   # clear PG tables first

Requires: DATABASE_URL in env (load from .env via python-dotenv).
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

# Load swastik_property_api/.env (override=True so shell/Next DATABASE_URL=file:... does not win)
_API_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_API_ROOT / ".env", override=True)


def _parse_dt(v: str | int | float | datetime | None) -> datetime | None:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v
    if isinstance(v, (int, float)):
        ts = float(v)
        if ts > 1e12:
            ts /= 1000.0
        return datetime.fromtimestamp(ts, tz=timezone.utc).replace(tzinfo=None)
    if isinstance(v, str):
        try:
            return datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            return datetime.utcnow()
    return None


def _to_asyncpg_dsn(url: str) -> str:
    u = url.strip()
    if u.startswith("postgresql+asyncpg://"):
        return u.replace("postgresql+asyncpg://", "postgresql://", 1)
    return u


def _qi(ident: str) -> str:
    """Quote a SQLite identifier (Prisma uses quoted names like \"User\")."""
    return '"' + ident.replace('"', '""') + '"'


def _list_sqlite_tables(sq: sqlite3.Connection) -> list[str]:
    return [
        r[0]
        for r in sq.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_prisma_%'"
        ).fetchall()
    ]


def _resolve_table(available: set[str], candidates: tuple[str, ...]) -> str | None:
    """Pick first candidate that exists (exact or case-insensitive)."""
    if not available:
        return None
    lower_map = {t.lower(): t for t in available}
    for c in candidates:
        if c in available:
            return c
        if c.lower() in lower_map:
            return lower_map[c.lower()]
    return None


async def migrate(sqlite_path: Path, truncate: bool) -> None:
    import asyncpg

    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        print("DATABASE_URL is not set.", file=sys.stderr)
        sys.exit(1)

    if not sqlite_path.is_file():
        print(f"SQLite file not found: {sqlite_path}", file=sys.stderr)
        print("Create it with: cd ../swastik_property && npx prisma db push && npm run db:seed", file=sys.stderr)
        sys.exit(1)

    resolved_sqlite = sqlite_path.resolve()

    # Plain path (not uri=) so we never create a new empty DB; is_file() already passed.
    sq = sqlite3.connect(str(resolved_sqlite))
    sq.row_factory = sqlite3.Row

    tables = set(_list_sqlite_tables(sq))
    if not tables:
        print(
            f"No tables in {sqlite_path}. Run: cd ../swastik_property && npx prisma db push && npm run db:seed",
            file=sys.stderr,
        )
        sq.close()
        sys.exit(1)

    t_user = _resolve_table(tables, ("User", "users"))
    t_property = _resolve_table(tables, ("Property", "properties"))
    t_image = _resolve_table(tables, ("PropertyImage", "property_images"))
    t_furn = _resolve_table(tables, ("Furnishing", "furnishings"))
    t_fac = _resolve_table(tables, ("Facilities", "facilities"))
    t_enq = _resolve_table(tables, ("Enquiry", "enquiries"))

    missing = [
        (name, tbl)
        for name, tbl in (
            ("User", t_user),
            ("Property", t_property),
            ("PropertyImage", t_image),
            ("Furnishing", t_furn),
            ("Facilities", t_fac),
            ("Enquiry", t_enq),
        )
        if tbl is None
    ]
    if missing:
        print(
            "Could not find SQLite tables for: " + ", ".join(m[0] for m in missing),
            file=sys.stderr,
        )
        print(f"Tables present in SQLite: {sorted(tables)}", file=sys.stderr)
        sq.close()
        sys.exit(1)

    dsn = _to_asyncpg_dsn(db_url)
    conn = await asyncpg.connect(dsn, statement_cache_size=0)

    try:
        if truncate:
            await conn.execute(
                "TRUNCATE enquiries, facilities, furnishings, property_images, properties, users "
                "RESTART IDENTITY CASCADE"
            )
            print("PostgreSQL tables truncated.")

        # --- Users ---
        users = sq.execute(f"SELECT * FROM {_qi(t_user)}").fetchall()
        for r in users:
            row = dict(r)
            await conn.execute(
                """
                INSERT INTO users (id, name, email, password, phone, role, active, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                ON CONFLICT (id) DO UPDATE SET
                  name = EXCLUDED.name,
                  email = EXCLUDED.email,
                  password = EXCLUDED.password,
                  phone = EXCLUDED.phone,
                  role = EXCLUDED.role,
                  active = EXCLUDED.active,
                  updated_at = EXCLUDED.updated_at
                """,
                row["id"],
                row["name"],
                row["email"],
                row["password"],
                row["phone"],
                row["role"],
                bool(row["active"]),
                _parse_dt(row["createdAt"]),
                _parse_dt(row["updatedAt"]),
            )
        print(f"Users: {len(users)}")

        # --- Properties ---
        props = sq.execute(f"SELECT * FROM {_qi(t_property)}").fetchall()
        for r in props:
            row = dict(r)
            await conn.execute(
                """
                INSERT INTO properties (
                  id, title, price, property_type, bhk, location, address, area_sqft,
                  facing, overlooking, property_age, description, status, seller_id, created_at, updated_at
                )
                VALUES (
                  $1, $2, $3, $4, $5, $6, $7, $8,
                  $9, $10, $11, $12, $13, $14, $15, $16
                )
                ON CONFLICT (id) DO UPDATE SET
                  title = EXCLUDED.title,
                  price = EXCLUDED.price,
                  status = EXCLUDED.status,
                  updated_at = EXCLUDED.updated_at
                """,
                row["id"],
                row["title"],
                row["price"],
                row["propertyType"],
                row["bhk"],
                row["location"],
                row["address"],
                row["areaSqft"],
                row["facing"],
                row["overlooking"],
                row["propertyAge"],
                row["description"],
                row["status"],
                row["sellerId"],
                _parse_dt(row["createdAt"]),
                _parse_dt(row["updatedAt"]),
            )
        print(f"Properties: {len(props)}")

        # --- PropertyImage ---
        imgs = sq.execute(f"SELECT * FROM {_qi(t_image)}").fetchall()
        for r in imgs:
            row = dict(r)
            await conn.execute(
                """
                INSERT INTO property_images (id, image_url, property_id)
                VALUES ($1, $2, $3)
                ON CONFLICT (id) DO NOTHING
                """,
                row["id"],
                row["imageUrl"],
                row["propertyId"],
            )
        print(f"Property images: {len(imgs)}")

        # --- Furnishing ---
        furn = sq.execute(f"SELECT * FROM {_qi(t_furn)}").fetchall()
        for r in furn:
            row = dict(r)
            await conn.execute(
                """
                INSERT INTO furnishings (
                  id, wardrobe_count, water_purifier, fans, exhaust_fans, lights,
                  modular_kitchen, chimney, ac, beds, dining_table, geyser, microwave,
                  fridge, sofa, stove, tv, washing_machine, property_id
                )
                VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19)
                ON CONFLICT (id) DO UPDATE SET property_id = EXCLUDED.property_id
                """,
                row["id"],
                row["wardrobeCount"],
                bool(row["waterPurifier"]),
                row["fans"],
                row["exhaustFans"],
                row["lights"],
                bool(row["modularKitchen"]),
                bool(row["chimney"]),
                row["ac"],
                row["beds"],
                bool(row["diningTable"]),
                bool(row["geyser"]),
                bool(row["microwave"]),
                bool(row["fridge"]),
                bool(row["sofa"]),
                bool(row["stove"]),
                bool(row["tv"]),
                bool(row["washingMachine"]),
                row["propertyId"],
            )
        print(f"Furnishings: {len(furn)}")

        # --- Facilities ---
        facs = sq.execute(f"SELECT * FROM {_qi(t_fac)}").fetchall()
        for r in facs:
            row = dict(r)
            await conn.execute(
                """
                INSERT INTO facilities (
                  id, covered_parking, open_parking, corner_property, gated_society,
                  vastu_compliant, power_backup, piped_gas, property_id
                )
                VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
                ON CONFLICT (id) DO UPDATE SET property_id = EXCLUDED.property_id
                """,
                row["id"],
                row["coveredParking"],
                row["openParking"],
                bool(row["cornerProperty"]),
                bool(row["gatedSociety"]),
                bool(row["vastuCompliant"]),
                bool(row["powerBackup"]),
                bool(row["pipedGas"]),
                row["propertyId"],
            )
        print(f"Facilities: {len(facs)}")

        # --- Enquiries ---
        enqs = sq.execute(f"SELECT * FROM {_qi(t_enq)}").fetchall()
        for r in enqs:
            row = dict(r)
            await conn.execute(
                """
                INSERT INTO enquiries (id, message, status, buyer_id, property_id, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                ON CONFLICT (id) DO NOTHING
                """,
                row["id"],
                row["message"],
                row["status"],
                row["buyerId"],
                row["propertyId"],
                _parse_dt(row["createdAt"]),
                _parse_dt(row["updatedAt"]),
            )
        print(f"Enquiries: {len(enqs)}")

        print("Done.")
    finally:
        await conn.close()
        sq.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate Prisma SQLite → Postgres (FastAPI schema)")
    default_sqlite = _API_ROOT.parent / "swastik_property" / "prisma" / "dev.db"
    parser.add_argument(
        "--sqlite",
        type=Path,
        default=default_sqlite,
        help=f"Path to Prisma SQLite DB (default: {default_sqlite})",
    )
    parser.add_argument(
        "--truncate",
        action="store_true",
        help="TRUNCATE Postgres tables before import (destructive)",
    )
    args = parser.parse_args()
    asyncio.run(migrate(args.sqlite, args.truncate))


if __name__ == "__main__":
    main()
