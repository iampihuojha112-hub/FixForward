
"""Verifies the Supabase JWT, then checks organization membership/role using the USER's token,
so the database RLS policies apply on top of this check."""

from dataclasses import dataclass
from uuid import UUID

import jwt
from fastapi import Depends, Header, HTTPException

from .config import get_settings
from ..repositories.rest import Rest, get_rest


@dataclass
class User:
    id: str
    token: str


def current_user(authorization: str = Header(default="")) -> User:
    s = get_settings()

    if not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Missing bearer token")

    token = authorization[7:]

    if not s.supabase_jwt_secret:
        raise HTTPException(
            503,
            "Authentication is not configured (SUPABASE_JWT_SECRET)."
        )

    try:
        data = jwt.decode(
            token,
            s.supabase_jwt_secret,
            algorithms=["HS256"],
            audience="authenticated"
        )
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token")

    return User(id=data["sub"], token=token)


@dataclass
class Ctx:
    user: User
    org_id: str
    role: str
    rest: Rest


async def _ctx(org_id: UUID, user: User, rest: Rest) -> Ctx:
    rows = await rest.select(
        "memberships",
        user.token,
        {
            "organization_id": f"eq.{org_id}",
            "user_id": f"eq.{user.id}",
            "select": "role"
        }
    )

    if not rows:
        raise HTTPException(403, "Not a member of this organization")

    return Ctx(user, str(org_id), rows[0]["role"], rest)


async def member_ctx(
    org_id: UUID,
    user: User = Depends(current_user),
    rest: Rest = Depends(get_rest)
) -> Ctx:
    return await _ctx(org_id, user, rest)


async def admin_ctx(
    org_id: UUID,
    user: User = Depends(current_user),
    rest: Rest = Depends(get_rest)
) -> Ctx:
    c = await _ctx(org_id, user, rest)

    if c.role != "admin":
        raise HTTPException(403, "Administrator role required")

    return c
