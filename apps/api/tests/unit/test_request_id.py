from uuid import UUID

import httpx
import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from orchestrasecai.api.middleware.request_id import RequestIdMiddleware
from orchestrasecai.observability.context import get_context_dict


@pytest.mark.parametrize("ids", [[], ["req-123.a"], ["a" * 65], ["a", "b"], ["a b"]])
async def test_request_boundary(ids):
    async def denied(request):
        assert request.state.request_id == get_context_dict()["request_id"]
        return JSONResponse({"id": request.state.request_id}, status_code=403)

    app = Starlette(routes=[Route("/", denied)])
    app.add_middleware(RequestIdMiddleware)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as client:
        result = await client.get("http://test/", headers=[("X-Request-Id", item) for item in ids])
    assert result.status_code == 403
    rid = result.headers["X-Request-Id"]
    assert result.json()["id"] == rid
    if ids == ["req-123.a"]:
        assert rid == ids[0]
    else:
        assert UUID(rid).version == 4
    assert result.headers["X-Content-Type-Options"] == "nosniff"
    assert result.headers["Cache-Control"] == "no-store"
    assert get_context_dict()["request_id"] is None
