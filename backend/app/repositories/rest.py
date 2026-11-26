"""Thin PostgREST client. Always forwards the caller's JWT so Postgres RLS is enforced."""
import httpx
from fastapi import HTTPException
from ..core.config import get_settings


class Rest:
    def __init__(self, base: str, anon: str):
        self.base, self.anon = base.rstrip("/"), anon

    def _h(self, token, extra=None):
        h = {"apikey": self.anon, "Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        return {**h, **(extra or {})}

    async def _req(self, method, path, token, **kw):
        if not self.base:
            raise HTTPException(503, "Supabase is not configured (SUPABASE_URL).")
        extra = kw.pop("headers", None)
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.request(method, f"{self.base}{path}", headers=self._h(token, extra), **kw)
        if r.status_code >= 400:
            code = r.status_code if r.status_code in (400, 401, 403, 404, 409) else 502
            raise HTTPException(code, f"Database request failed: {r.text[:200]}")
        return r.json() if r.content else None

    async def select(self, table, token, params=None):
        return await self._req("GET", f"/rest/v1/{table}", token, params=params or {})

    async def insert(self, table, token, rows):
        return await self._req("POST", f"/rest/v1/{table}", token, json=rows,
                               headers={"Prefer": "return=representation"})

    async def update(self, table, token, match, values):
        return await self._req("PATCH", f"/rest/v1/{table}", token, params=match, json=values,
                               headers={"Prefer": "return=representation"})

    async def delete(self, table, token, match):
        return await self._req("DELETE", f"/rest/v1/{table}", token, params=match)

    async def rpc(self, fn, token, args):
        return await self._req("POST", f"/rest/v1/rpc/{fn}", token, json=args)

    async def storage_download(self, bucket: str, path: str, token: str) -> bytes:
        if not self.base:
            raise HTTPException(503, "Supabase is not configured (SUPABASE_URL).")
        async with httpx.AsyncClient(timeout=60) as c:
            r = await c.get(f"{self.base}/storage/v1/object/{bucket}/{path}", headers={"apikey": self.anon, "Authorization": f"Bearer {token}"})
        if r.status_code >= 400:
            raise HTTPException(404, "File not found or not accessible")
        return r.content

    async def ping(self) -> bool:
        if not self.base:
            return False
        try:
            async with httpx.AsyncClient(timeout=5) as c:
                r = await c.get(f"{self.base}/rest/v1/", headers={"apikey": self.anon})
            return r.status_code < 500
        except httpx.HTTPError:
            return False


def get_rest() -> Rest:
    s = get_settings()
    return Rest(s.supabase_url, s.supabase_anon_key)


def get_service_rest():
    """Optional privileged client for SYSTEM jobs only (never used to answer a user's data request)."""
    s = get_settings()
    return Rest(s.supabase_url, s.supabase_service_role_key) if s.supabase_service_role_key and s.supabase_url else None
