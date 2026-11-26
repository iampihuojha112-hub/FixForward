from enum import Enum
import secrets
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from ..core.auth import User, current_user, member_ctx, admin_ctx, Ctx
from ..repositories.rest import Rest, get_rest

router = APIRouter(prefix="/api", tags=["organizations"])


class OrgType(str, Enum):
    education = "education"; healthcare = "healthcare"; corporate = "corporate"
    residential = "residential"; industrial = "industrial"; public = "public"


class OrgIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    org_type: OrgType


class JoinIn(BaseModel):
    invite_code: str = Field(min_length=4, max_length=64)


class LocationIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: str = "area"
    parent_id: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class LangIn(BaseModel):
    preferred_language: str = Field(pattern="^(en|hi|kn)$")


@router.get("/me/orgs")
async def my_orgs(user: User = Depends(current_user), rest: Rest = Depends(get_rest)):
    return await rest.select("memberships", user.token,
                             {"user_id": f"eq.{user.id}", "select": "role,organizations(id,name,org_type)"})


@router.post("/orgs", status_code=201)
async def create_org(body: OrgIn, user: User = Depends(current_user), rest: Rest = Depends(get_rest)):
    return {"id": await rest.rpc("create_organization", user.token, {"p_name": body.name, "p_type": body.org_type.value})}


@router.post("/orgs/join")
async def join_org(body: JoinIn, user: User = Depends(current_user), rest: Rest = Depends(get_rest)):
    return {"id": await rest.rpc("join_organization", user.token, {"p_code": body.invite_code})}


@router.put("/me/language")
async def set_language(body: LangIn, user: User = Depends(current_user), rest: Rest = Depends(get_rest)):
    await rest._req("POST", "/rest/v1/profiles", user.token, json={"user_id": user.id, **body.model_dump()},
                    headers={"Prefer": "resolution=merge-duplicates,return=minimal"})
    return {"ok": True}


@router.get("/orgs/{org_id}/invite")
async def invite(c: Ctx = Depends(admin_ctx)):
    rows = await c.rest.select("organizations", c.user.token, {"id": f"eq.{c.org_id}", "select": "invite_code"})
    return rows[0]


@router.get("/orgs/{org_id}/categories")
async def categories(c: Ctx = Depends(member_ctx)):
    return await c.rest.select("categories", c.user.token, {"organization_id": f"eq.{c.org_id}"})


@router.get("/orgs/{org_id}/locations")
async def locations(c: Ctx = Depends(member_ctx)):
    return await c.rest.select("locations", c.user.token, {"organization_id": f"eq.{c.org_id}", "order": "name"})


@router.post("/orgs/{org_id}/locations", status_code=201)
async def add_location(body: LocationIn, c: Ctx = Depends(admin_ctx)):
    return (await c.rest.insert("locations", c.user.token, {**body.model_dump(), "organization_id": c.org_id}))[0]




class ProfileIn(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    preferred_language: str | None = Field(default=None, pattern="^(en|hi|kn)$")


class OrgUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    org_type: OrgType | None = None
    settings: dict | None = None


class CategoryIn(BaseModel):
    key: str = Field(min_length=2, max_length=40, pattern="^[a-z0-9_]+$")
    labels: dict[str, str]
    weight: int = Field(default=5, ge=0, le=10)
    risk_group: str | None = Field(default=None, max_length=40)


class CategoryUpdate(BaseModel):
    labels: dict[str, str] | None = None
    weight: int | None = Field(default=None, ge=0, le=10)
    risk_group: str | None = Field(default=None, max_length=40)


class LocationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    kind: str | None = Field(default=None, pattern="^(site|building|floor|room|area|asset)$")
    parent_id: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class RoleIn(BaseModel):
    role: str = Field(pattern="^(admin|reporter)$")


@router.get("/me/profile")
async def get_profile(user: User = Depends(current_user), rest: Rest = Depends(get_rest)):
    rows = await rest.select("profiles", user.token, {"user_id": f"eq.{user.id}"})
    return rows[0] if rows else {"user_id": user.id, "full_name": None, "preferred_language": "en"}


@router.put("/me/profile")
async def put_profile(body: ProfileIn, user: User = Depends(current_user), rest: Rest = Depends(get_rest)):
    vals = {k: v for k, v in body.model_dump().items() if v is not None}
    if not vals:
        raise HTTPException(400, "Nothing to update")
    await rest._req("POST", "/rest/v1/profiles", user.token, json={"user_id": user.id, **vals},
                    headers={"Prefer": "resolution=merge-duplicates,return=minimal"})
    return {"ok": True}


@router.patch("/orgs/{org_id}")
async def update_org(body: OrgUpdate, c: Ctx = Depends(admin_ctx)):
    vals = {k: (v.value if isinstance(v, Enum) else v) for k, v in body.model_dump().items() if v is not None}
    if not vals:
        raise HTTPException(400, "Nothing to update")
    rows = await c.rest.update("organizations", c.user.token, {"id": f"eq.{c.org_id}"}, vals)
    return rows[0]


@router.post("/orgs/{org_id}/invite/rotate")
async def rotate_invite(c: Ctx = Depends(admin_ctx)):
    rows = await c.rest.update("organizations", c.user.token, {"id": f"eq.{c.org_id}"}, {"invite_code": secrets.token_hex(6)})
    return {"invite_code": rows[0]["invite_code"]}


@router.post("/orgs/{org_id}/categories", status_code=201)
async def add_category(body: CategoryIn, c: Ctx = Depends(admin_ctx)):
    return (await c.rest.insert("categories", c.user.token, {**body.model_dump(), "organization_id": c.org_id}))[0]


@router.patch("/orgs/{org_id}/categories/{category_id}")
async def update_category(category_id: str, body: CategoryUpdate, c: Ctx = Depends(admin_ctx)):
    vals = body.model_dump(exclude_unset=True)
    rows = await c.rest.update("categories", c.user.token, {"id": f"eq.{category_id}", "organization_id": f"eq.{c.org_id}"}, vals)
    if not rows:
        raise HTTPException(404, "Category not found")
    return rows[0]


@router.delete("/orgs/{org_id}/categories/{category_id}")
async def delete_category(category_id: str, c: Ctx = Depends(admin_ctx)):
    used = await c.rest.select("reports", c.user.token, {"category_id": f"eq.{category_id}", "select": "id", "limit": 1})
    if used:
        raise HTTPException(409, "This category is used by existing reports and cannot be deleted")
    await c.rest.delete("categories", c.user.token, {"id": f"eq.{category_id}", "organization_id": f"eq.{c.org_id}"})
    return {"ok": True}


@router.patch("/orgs/{org_id}/locations/{location_id}")
async def update_location(location_id: str, body: LocationUpdate, c: Ctx = Depends(admin_ctx)):
    vals = body.model_dump(exclude_unset=True)
    if "latitude" in vals or "longitude" in vals:
        if (vals.get("latitude") is None) != (vals.get("longitude") is None):
            raise HTTPException(400, "latitude and longitude must be given together")
    rows = await c.rest.update("locations", c.user.token, {"id": f"eq.{location_id}", "organization_id": f"eq.{c.org_id}"}, vals)
    if not rows:
        raise HTTPException(404, "Location not found")
    return rows[0]


@router.delete("/orgs/{org_id}/locations/{location_id}")
async def delete_location(location_id: str, c: Ctx = Depends(admin_ctx)):
    used = await c.rest.select("reports", c.user.token, {"location_id": f"eq.{location_id}", "select": "id", "limit": 1})
    if used:
        raise HTTPException(409, "This location is used by existing reports and cannot be deleted")
    await c.rest.delete("locations", c.user.token, {"id": f"eq.{location_id}", "organization_id": f"eq.{c.org_id}"})
    return {"ok": True}


@router.get("/orgs/{org_id}/members")
async def members(c: Ctx = Depends(admin_ctx)):
    return await c.rest.rpc("org_members", c.user.token, {"p_org": c.org_id})


@router.patch("/orgs/{org_id}/members/{user_id}")
async def set_role(user_id: str, body: RoleIn, c: Ctx = Depends(admin_ctx)):
    await c.rest.rpc("set_member_role", c.user.token, {"p_org": c.org_id, "p_user": user_id, "p_role": body.role})
    return {"ok": True}


@router.delete("/orgs/{org_id}/members/{user_id}")
async def remove_member(user_id: str, c: Ctx = Depends(admin_ctx)):
    await c.rest.rpc("remove_member", c.user.token, {"p_org": c.org_id, "p_user": user_id})
    return {"ok": True}


@router.get("/orgs/{org_id}/audit")
async def audit(c: Ctx = Depends(admin_ctx), entity: str | None = None, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    params = {"organization_id": f"eq.{c.org_id}", "order": "created_at.desc", "limit": limit, "offset": offset}
    if entity:
        params["entity"] = f"eq.{entity}"
    return await c.rest.select("audit_logs", c.user.token, params)
