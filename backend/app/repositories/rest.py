
"""Thin PostgREST client. Always forwards the caller's JWT so Postgres RLS is enforced."""

import httpx
import logging
import time

from fastapi import HTTPException, Request
from ..core.config import get_settings


logger = logging.getLogger(__name__)


class Rest:
    def __init__(self, base: str, anon: str, client: httpx.AsyncClient):
        self.base, self.anon = base.rstrip("/"), anon
        self.client = client

    def _h(self, token, extra=None):
        h = {
            "apikey": self.anon,
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        return {**h, **(extra or {})}

    async def _req(self, method, path, token, **kw):
        if not self.base:
            raise HTTPException(
                503,
                "Supabase is not configured (SUPABASE_URL)."
            )

        extra = kw.pop("headers", None)

        start = time.perf_counter()
        status_code = "ERROR"

        try:
            r = await self.client.request(
                method,
                f"{self.base}{path}",
                headers=self._h(token, extra),
                timeout=20,
                **kw
            )

            status_code = r.status_code

            if r.status_code >= 400:
                code = (
                    r.status_code
                    if r.status_code in (400, 401, 403, 404, 409)
                    else 502
                )

                raise HTTPException(
                    code,
                    f"Database request failed: {r.text[:200]}"
                )

            return r.json() if r.content else None

        finally:
            elapsed = time.perf_counter() - start

            logger.info(
                "[SUPABASE TIMING] %s %s | status=%s | took=%.3fs",
                method,
                path,
                status_code,
                elapsed
            )

    async def select(self, table, token, params=None):
        return await self._req(
            "GET",
            f"/rest/v1/{table}",
            token,
            params=params or {}
        )

    async def insert(self, table, token, rows):
        return await self._req(
            "POST",
            f"/rest/v1/{table}",
            token,
            json=rows,
            headers={"Prefer": "return=representation"}
        )

    async def update(self, table, token, match, values):
        return await self._req(
            "PATCH",
            f"/rest/v1/{table}",
            token,
            params=match,
            json=values,
            headers={"Prefer": "return=representation"}
        )

    async def delete(self, table, token, match):
        return await self._req(
            "DELETE",
            f"/rest/v1/{table}",
            token,
            params=match
        )

    async def rpc(self, fn, token, args):
        return await self._req(
            "POST",
            f"/rest/v1/rpc/{fn}",
            token,
            json=args
        )

    async def storage_download(self, bucket: str, path: str, token: str) -> bytes:
        if not self.base:
            raise HTTPException(
                503,
                "Supabase is not configured (SUPABASE_URL)."
            )

        r = await self.client.get(
            f"{self.base}/storage/v1/object/{bucket}/{path}",
            headers={
                "apikey": self.anon,
                "Authorization": f"Bearer {token}"
            },
            timeout=60
        )

        if r.status_code >= 400:
            raise HTTPException(404, "File not found or not accessible")

        return r.content

    async def ping(self) -> bool:
        if not self.base:
            return False

        try:
            r = await self.client.get(
                f"{self.base}/rest/v1/",
                headers={"apikey": self.anon},
                timeout=5
            )
            return r.status_code < 500
        except httpx.HTTPError:
            return False


def get_rest(request: Request) -> Rest:
    s = get_settings()

    return Rest(
        s.supabase_url,
        s.supabase_anon_key,
        request.app.state.http_client
    )
