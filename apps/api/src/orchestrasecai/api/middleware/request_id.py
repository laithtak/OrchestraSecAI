import re
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from orchestrasecai.observability.context import bind_context, clear_context

_REQUEST_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,63}")


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        values = request.headers.getlist("X-Request-Id")
        rid = (
            values[0]
            if len(values) == 1 and _REQUEST_ID.fullmatch(values[0])
            else str(uuid.uuid4())
        )
        request.state.request_id = rid
        bind_context(request_id=rid)
        try:
            response = await call_next(request)
            response.headers["X-Request-Id"] = rid
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["Cache-Control"] = "no-store"
            return response
        finally:
            clear_context()
