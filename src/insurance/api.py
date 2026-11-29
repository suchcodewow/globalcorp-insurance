"""HTTP API. Paths and JSON follow globalcorp-heritage/docs/api-contracts.md."""

from __future__ import annotations

import logging
import os
from collections.abc import Iterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Path, Request
from fastapi.responses import JSONResponse

from insurance.generator import CustomerGenerator
from insurance.models import Claim, ClaimRequest, ClaimResult, Policy
from insurance.service import InsuranceService, normalize_username
from insurance.settings import StorageMode, connection_string, storage_mode
from insurance.storage.base import InsuranceRepository
from insurance.storage.memory import InMemoryInsuranceRepository

log = logging.getLogger("globalcorp.insurance")


class InvalidUsername(Exception):
    pass


def _username(value: Annotated[str, Path(alias="username")]) -> str:
    normalized = normalize_username(value)
    if normalized is None:
        raise InvalidUsername
    return normalized


# Module level on purpose: with postponed annotations FastAPI resolves this name from module globals.
User = Annotated[str, Depends(_username)]


def create_app(repository: InsuranceRepository | None = None, generator: CustomerGenerator | None = None,
               env: dict[str, str] | None = None) -> FastAPI:
    """Builds the app. Tests pass a repository/generator; production reads STORAGE_MODE."""
    env = dict(os.environ) if env is None else env
    mode = storage_mode(env) if repository is None else None
    pool = None

    if repository is None:
        if mode is StorageMode.DB:
            from psycopg_pool import ConnectionPool

            from insurance.storage.postgres import PostgresInsuranceRepository

            # open=False: start even if the database isn't up yet; readiness reports it.
            pool = ConnectionPool(connection_string(env), min_size=1, max_size=5, open=False)
            repository = PostgresInsuranceRepository(pool)
        else:
            repository = InMemoryInsuranceRepository()
    storage_name = (mode or StorageMode.MEMORY).value if mode else type(repository).__name__

    service = InsuranceService(repository, generator or CustomerGenerator())

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> Iterator[None]:
        if pool is not None:
            pool.open(wait=False)
        log.info("globalcorp-insurance starting with %s storage", storage_name)
        yield
        if pool is not None:
            pool.close()

    app = FastAPI(title="globalcorp-insurance", version="0.1.0", lifespan=lifespan)

    @app.exception_handler(InvalidUsername)
    async def invalid_username(_: Request, __: InvalidUsername) -> JSONResponse:
        return JSONResponse(status_code=400, media_type="application/problem+json", content={
            "type": "about:blank", "title": "Invalid username", "status": 400,
            "detail": "Usernames are 1-64 characters: letters, numbers and . _ @ -"})

    @app.get("/")
    def info() -> dict[str, str]:
        return {"service": "globalcorp-insurance", "storage": storage_name}

    @app.get("/health/live")
    def live() -> dict[str, str]:
        return {"status": "Healthy"}

    @app.get("/health/ready")
    def ready() -> JSONResponse:
        if repository.is_ready():
            return JSONResponse({"status": "Healthy"})
        return JSONResponse(status_code=503, content={
            "status": "Unhealthy", "detail": "Database unreachable or schema not applied (run the Liquibase changelog)."})

    @app.get("/api/v1/users/{username}/policies", response_model=list[Policy], response_model_by_alias=True)
    def policies(user: User) -> list[Policy]:
        return service.policies(user)

    @app.get("/api/v1/users/{username}/claims", response_model=list[Claim], response_model_by_alias=True)
    def claims(user: User) -> list[Claim]:
        return service.claims(user)

    @app.post("/api/v1/users/{username}/claims", response_model=ClaimResult, response_model_by_alias=True)
    def file_claim(user: User, request: ClaimRequest) -> ClaimResult:
        return service.file_claim(user, request)

    return app


def app() -> FastAPI:  # uvicorn --factory insurance.api:app
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    return create_app()
