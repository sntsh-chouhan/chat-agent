import argparse
import asyncio

from sqlalchemy import select

from app.core.config import settings
from app.core.db import AsyncSessionLocal
from app.core.security import hash_password
from app.domains.departments.models import Department
from app.domains.roles.models import Role
from app.domains.users.models import User


async def seed_admin(email: str, full_name: str) -> None:
    async with AsyncSessionLocal() as db:
        department = await db.scalar(select(Department).where(Department.name == "General"))
        if department is None:
            department = Department(name="General", description="Default department")
            db.add(department)
            await db.flush()

        admin_role = await db.scalar(select(Role).where(Role.name == "admin"))
        if admin_role is None:
            admin_role = Role(name="admin", description="Full administrative access")
            db.add(admin_role)
            await db.flush()

        existing = await db.scalar(select(User).where(User.email == email))
        if existing is not None:
            print(f"User {email} already exists, skipping.")
            return

        user = User(
            email=email,
            full_name=full_name,
            hashed_password=hash_password(settings.DEFAULT_PASSWORD),
            department_id=department.id,
            must_change_password=True,
            roles=[admin_role],
        )
        db.add(user)
        await db.commit()
        print(f"Created admin user {email} with temporary password '{settings.DEFAULT_PASSWORD}'.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed the first admin user")
    parser.add_argument("--email", required=True)
    parser.add_argument("--full-name", required=True)
    args = parser.parse_args()

    asyncio.run(seed_admin(args.email, args.full_name))
