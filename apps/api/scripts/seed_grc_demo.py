"""Create synthetic GRC demo actors in a local test or development database.

Set OSC_GRC_DEMO_PASSWORD or enter a password when prompted. Use a dedicated
database with Alembic migrations applied. Re-running leaves existing actors intact.
"""

import asyncio
import os
from getpass import getpass

from sqlalchemy import select
from sqlalchemy.engine import make_url

from orchestrasecai.config import get_settings
from orchestrasecai.persistence.session import async_session_factory, engine
from orchestrasecai.persistence.tables.core import Organization, User, UserRole
from orchestrasecai.security.auth import hash_password

DEMO_USERS = {
    "grc-alpha-demo": (
        "Synthetic GRC demo organization",
        (
            ("grc-author@orchestra.example", UserRole.analyst),
            ("grc-reviewer@orchestra.example", UserRole.owner),
        ),
    ),
    "grc-alpha-other-demo": (
        "Synthetic GRC second organization",
        (("grc-outsider@orchestra.example", UserRole.owner),),
    ),
}


async def seed(password: str) -> None:
    try:
        async with async_session_factory.begin() as db:
            for slug, (name, actors) in DEMO_USERS.items():
                org = await db.scalar(select(Organization).where(Organization.slug == slug))
                if org is None:
                    org = Organization(name=name, slug=slug)
                    db.add(org)
                    await db.flush()
                if org.name != name:
                    raise RuntimeError("Demo organization slug belongs to a different organization")
                for email, role in actors:
                    actor = await db.scalar(select(User).where(User.email == email))
                    if actor is None:
                        db.add(
                            User(
                                org_id=org.id,
                                email=email,
                                password_hash=hash_password(password),
                                role=role,
                                is_active=True,
                            )
                        )
                    elif actor.org_id != org.id or actor.role != role or not actor.is_active:
                        raise RuntimeError(f"Demo user conflicts with an existing account: {email}")
    finally:
        await engine.dispose()


def main() -> None:
    settings = get_settings()
    database = make_url(settings.database_url)
    if settings.app_env not in {"development", "test"} or database.host not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise SystemExit("The demo requires a local database and development or test mode.")
    password = os.environ.get("OSC_GRC_DEMO_PASSWORD") or getpass("Demo password: ")
    if len(password) < 12:
        raise SystemExit("Use a demo password of at least 12 characters.")
    asyncio.run(seed(password))
    print("Demo actors: grc-author@orchestra.example, grc-reviewer@orchestra.example,")
    print("and grc-outsider@orchestra.example. Existing accounts retained their passwords.")


if __name__ == "__main__":
    main()
