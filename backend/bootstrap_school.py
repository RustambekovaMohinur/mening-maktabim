"""CLI tool to bootstrap the first real School + Director on a clean database.

Usage:
    python bootstrap_school.py \
        --school-name "Toshkent 1-sonli maktab" \
        --school-code "TSH-001" \
        --address "Mustaqillik ko'chasi, 1-uy" \
        --director-name "Karimov Jasur" \
        --email "director@maktab.uz" \
        --password "StrongPassword123!"
"""

from __future__ import annotations

import argparse
import asyncio

from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import AsyncSessionLocal, engine, init_db
from app.models.enums import UserRole
from app.models.user_school import School, User


async def create_initial_school_and_director(args: argparse.Namespace) -> None:
    await init_db()
    async with AsyncSessionLocal() as db:
        existing_code = (
            await db.execute(select(School).where(School.code == args.school_code.strip().upper()))
        ).scalar_one_or_none()
        if existing_code is not None:
            print(f"[bootstrap] School code '{existing_code.code}' already exists (ID={existing_code.id}).")
            school = existing_code
        else:
            school = School(
                name=args.school_name.strip(),
                code=args.school_code.strip().upper(),
                region=args.region.strip(),
                district=args.district.strip(),
                address=args.address.strip(),
                phone=args.school_phone,
                latitude=args.lat,
                longitude=args.lon,
                geofence_radius_meters=args.radius,
                is_active=True,
            )
            db.add(school)
            await db.flush()
            print(f"[bootstrap] Created school '{school.name}' (ID={school.id}, Code={school.code}).")

        existing_user = (
            await db.execute(select(User).where(User.email == args.email.strip().lower()))
        ).scalar_one_or_none()
        if existing_user is not None:
            print(f"[bootstrap] User '{existing_user.email}' already exists (ID={existing_user.id}).")
            await db.commit()
            return

        director = User(
            school_id=school.id,
            email=args.email.strip().lower(),
            phone=args.phone,
            full_name=args.director_name.strip(),
            hashed_password=hash_password(args.password),
            role=UserRole.DIRECTOR,
            is_active=True,
        )
        db.add(director)
        await db.commit()
        print(f"[bootstrap] Created director '{director.full_name}' <{director.email}> for school ID={school.id}.")


async def _main(args: argparse.Namespace) -> None:
    try:
        await create_initial_school_and_director(args)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bootstrap first real School + Director account.")
    parser.add_argument("--school-name", required=True)
    parser.add_argument("--school-code", required=True)
    parser.add_argument("--address", required=True)
    parser.add_argument("--region", default="Toshkent shahri")
    parser.add_argument("--district", default="Markaziy tuman")
    parser.add_argument("--school-phone", default=None)
    parser.add_argument("--lat", type=float, default=settings.SCHOOL_DEFAULT_LAT)
    parser.add_argument("--lon", type=float, default=settings.SCHOOL_DEFAULT_LON)
    parser.add_argument("--radius", type=float, default=settings.SCHOOL_RADIUS_METERS)
    parser.add_argument("--director-name", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--phone", default=None)
    asyncio.run(_main(parser.parse_args()))
