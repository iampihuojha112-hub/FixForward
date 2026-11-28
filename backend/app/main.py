
from contextlib import asynccontextmanager
import time

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .core.config import get_settings
from .api import orgs, reports, ops, ai


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http_client = httpx.AsyncClient(
        timeout=httpx.Timeout(20.0)
    )
    try:
        yield
    finally:
        await app.state.http_client.aclose()


app = FastAPI(
    title="FixForward API",
    version="0.1.0",
    lifespan=lifespan
)


@app.middleware("http")
async def log_request_time(request: Request, call_next):
    start = time.perf_counter()

    response = await call_next(request)

    elapsed = time.perf_counter() - start

    print(
        f"[TIMING] {request.method} {request.url.path} "
        f"took {elapsed:.2f}s"
    )

    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        o.strip()
        for o in get_settings().cors_origins.split(",")
        if o.strip()
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"]
)

for r in (orgs.router, reports.router, ops.router, ai.router):
    app.include_router(r)


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    return JSONResponse(
        {"detail": "Internal server error"},
        status_code=500
    )
