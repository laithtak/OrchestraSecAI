import pytest
from fastapi import APIRouter, FastAPI

from orchestrasecai.api.domains import Domain, mount_domains
from orchestrasecai.api.v1.router import api_router


def status():
    return {"available": True}


def test_manifest_preserves_published_api():
    app = FastAPI()
    app.include_router(api_router)
    paths = app.openapi()["paths"]
    for path in ("me", "scans", "grc/assessments", "grc/risks", "grc/ai/settings"):
        assert "get" in paths[f"/api/v1/{path}"]


def test_new_domain_requires_only_its_own_router():
    parent = APIRouter()
    example = APIRouter()
    example.add_api_route("/example", status)
    mount_domains(parent, (Domain("example", (example,)),))
    app = FastAPI()
    app.include_router(parent)
    assert "get" in app.openapi()["paths"]["/example"]


@pytest.mark.parametrize("error", ["name", "router", "endpoint", "empty"])
def test_invalid_manifest_is_atomic(error):
    parent = APIRouter()
    first = APIRouter()
    second = APIRouter()
    first.add_api_route("/example", status)
    second.add_api_route("/example" if error == "endpoint" else "/other", status)
    invalid = {
        "name": Domain("a", (second,)),
        "router": Domain("b", (first,)),
        "endpoint": Domain("b", (second,)),
        "empty": Domain("b", ()),
    }
    with pytest.raises(ValueError):
        mount_domains(parent, (Domain("a", (first,)), invalid[error]))
    assert not parent.routes
