import argparse
import asyncio
import getpass
import os

from sqlalchemy import func, select

from app.core.security import hash_password, validate_password_strength
from app.database.session import AsyncSessionLocal
from app.models.enums import RoleCode
from app.models.user import Role, User, UserRole
from app.services.audit_service import record_audit_log


async def bootstrap_first_admin(email: str, full_name: str, password: str) -> None:
    """Create the initial ADMINISTRATOR account once using explicit operator-supplied credentials."""
    validate_password_strength(password)
    normalized_email = email.strip().lower()

    async with AsyncSessionLocal() as db:
        existing_admin_count = await db.scalar(
            select(func.count(User.id))
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(Role.code == RoleCode.ADMINISTRATOR)
        )
        if existing_admin_count and existing_admin_count > 0:
            raise RuntimeError(
                "Bootstrap aborted: an ADMINISTRATOR account already exists."
            )

        admin_role = await db.scalar(select(Role).where(Role.code == RoleCode.ADMINISTRATOR))
        if admin_role is None:
            raise RuntimeError("ADMINISTRATOR role not found. Run seed_initial_data first.")

        existing_user = await db.scalar(select(User).where(User.email == normalized_email))
        if existing_user is not None:
            raise RuntimeError(f"User with email {normalized_email} already exists.")

        user = User(
            email=normalized_email,
            password_hash=hash_password(password),
            full_name=full_name.strip(),
            is_active=True,
        )
        db.add(user)
        await db.flush()

        db.add(UserRole(user_id=user.id, role_id=admin_role.id))
        await record_audit_log(
            db,
            action="BOOTSTRAP_ADMIN_CREATED",
            entity_type="User",
            entity_id=user.id,
            actor_id=user.id,
            after_data={"email": user.email, "role": RoleCode.ADMINISTRATOR.value},
        )
        await db.commit()
        print(f"Initial ADMINISTRATOR created: {user.email} (id={user.id})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap the first ResolvIQ administrator.")
    parser.add_argument("--email", required=True, help="Administrator email address")
    parser.add_argument("--full-name", required=True, help="Administrator full name")
    args = parser.parse_args()

    password = os.getenv("RESOLVIQ_BOOTSTRAP_ADMIN_PASSWORD") or getpass.getpass(
        "Enter strong administrator password: "
    )
    asyncio.run(bootstrap_first_admin(args.email, args.full_name, password))


if __name__ == "__main__":
    main()
