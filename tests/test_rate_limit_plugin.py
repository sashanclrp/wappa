from __future__ import annotations

from typing import Annotated

import httpx
import pytest
from fastapi import Depends, FastAPI
from started_app import started_async, stub_runtime

from wappa.core.plugins import RateLimitProfile, rate_limit
from wappa.core.plugins.rate_limit_plugin import LocalRateLimiter

ApiLimit = Annotated[None, Depends(rate_limit("api"))]
OneLimit = Annotated[None, Depends(rate_limit("one"))]
TwoLimit = Annotated[None, Depends(rate_limit("two"))]


@pytest.mark.asyncio
async def test_rate_limit_allows_requests_within_limit() -> None:
    app = await _app_with_route(
        "api", RateLimitProfile("api", limit=2, window_seconds=60)
    )

    async with _client(app) as client:
        first = await client.get("/items/inbox-1")
        second = await client.get("/items/inbox-1")

    assert first.status_code == 200
    assert second.status_code == 200


@pytest.mark.asyncio
async def test_rate_limit_rejects_requests_over_limit_with_retry_after() -> None:
    app = await _app_with_route(
        "api", RateLimitProfile("api", limit=1, window_seconds=60)
    )

    async with _client(app) as client:
        allowed = await client.get("/items/inbox-1")
        rejected = await client.get("/items/inbox-1")

    assert allowed.status_code == 200
    assert rejected.status_code == 429
    assert rejected.headers["retry-after"] == "60"


@pytest.mark.asyncio
async def test_rate_limit_unknown_profile_is_configuration_error() -> None:
    app = await _app_with_route(
        "missing", RateLimitProfile("api", limit=1, window_seconds=60)
    )

    async with _client(app) as client:
        with pytest.raises(RuntimeError, match="Unknown rate limit profile"):
            await client.get("/items/inbox-1")


@pytest.mark.asyncio
async def test_rate_limit_missing_plugin_is_configuration_error() -> None:
    app = stub_runtime(FastAPI())

    @app.get("/items/{inbox_id}", dependencies=[ApiLimit])
    async def endpoint(inbox_id: str) -> dict[str, str]:
        return {"inbox_id": inbox_id}

    # A route that uses rate_limit(...) fails startup, not its first request.
    with pytest.raises(RuntimeError, match="install RateLimitPlugin"):
        async with _client(app):
            pass


@pytest.mark.asyncio
async def test_rate_limit_can_key_by_inbox_id() -> None:
    app = await _app_with_route(
        "api",
        RateLimitProfile(
            "api",
            limit=1,
            window_seconds=60,
            key_by="inbox_id",
        ),
    )

    async with _client(app) as client:
        inbox_one = await client.get("/items/inbox-1")
        inbox_two = await client.get("/items/inbox-2")
        rejected = await client.get("/items/inbox-1")

    assert inbox_one.status_code == 200
    assert inbox_two.status_code == 200
    assert rejected.status_code == 429


@pytest.mark.asyncio
async def test_rate_limit_uses_canonical_inbox_header_not_url_shape() -> None:
    app = stub_runtime(FastAPI())
    app.state.wappa_rate_limiter = LocalRateLimiter(
        [RateLimitProfile("api", limit=1, window_seconds=60, key_by="inbox_id")]
    )

    @app.get("/native", dependencies=[ApiLimit])
    async def endpoint() -> dict[str, str]:
        return {"ok": "true"}

    async with _client(app) as client:
        first = await client.get("/native", headers={"X-Wappa-Inbox-ID": "one"})
        other = await client.get("/native", headers={"X-Wappa-Inbox-ID": "two"})
        rejected = await client.get("/native", headers={"X-Wappa-Inbox-ID": "one"})

    assert first.status_code == 200
    assert other.status_code == 200
    assert rejected.status_code == 429


@pytest.mark.asyncio
async def test_rate_limit_profiles_have_independent_windows() -> None:
    app = stub_runtime(FastAPI())
    app.state.wappa_rate_limiter = LocalRateLimiter(
        [
            RateLimitProfile("one", limit=1, window_seconds=60),
            RateLimitProfile("two", limit=1, window_seconds=60),
        ]
    )

    @app.get("/one/{inbox_id}", dependencies=[OneLimit])
    async def one(inbox_id: str) -> dict[str, str]:
        return {"inbox_id": inbox_id}

    @app.get("/two/{inbox_id}", dependencies=[TwoLimit])
    async def two(inbox_id: str) -> dict[str, str]:
        return {"inbox_id": inbox_id}

    async with _client(app) as client:
        one_allowed = await client.get("/one/inbox-1")
        two_allowed = await client.get("/two/inbox-1")
        one_rejected = await client.get("/one/inbox-1")
        two_rejected = await client.get("/two/inbox-1")

    assert one_allowed.status_code == 200
    assert two_allowed.status_code == 200
    assert one_rejected.status_code == 429
    assert two_rejected.status_code == 429


async def _app_with_route(profile_name: str, *profiles: RateLimitProfile) -> FastAPI:
    app = stub_runtime(FastAPI())
    app.state.wappa_rate_limiter = LocalRateLimiter(list(profiles))

    @app.get("/items/{inbox_id}", dependencies=[Depends(rate_limit(profile_name))])
    async def endpoint(inbox_id: str) -> dict[str, str]:
        return {"inbox_id": inbox_id}

    return app


def _client(app: FastAPI) -> httpx.AsyncClient:
    return started_async(app, base_url="http://testserver")
