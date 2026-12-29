"""Static domain composition. Only application code can register HTTP routers."""

from dataclasses import dataclass

from fastapi import APIRouter


@dataclass(frozen=True, slots=True)
class Domain:
    name: str
    routers: tuple[APIRouter, ...]


def mount_domains(parent: APIRouter, domains: tuple[Domain, ...]) -> None:
    """Validate the complete manifest before mounting any domain."""
    names: set[str] = set()
    seen: set[int] = set()
    endpoints: set[tuple[str, str]] = set()

    def reserve(router: APIRouter) -> None:
        if id(router) in seen:
            raise ValueError("Duplicate domain router")
        seen.add(id(router))
        for route in router.routes:
            for method in getattr(route, "methods", ()) or ():
                key = (method, route.path_format)
                if key in endpoints:
                    raise ValueError(f"Duplicate endpoint {method} {route.path_format}")
                endpoints.add(key)

    reserve(parent)
    for domain in domains:
        if not domain.name.strip() or domain.name in names or not domain.routers:
            raise ValueError("Invalid or duplicate domain")
        names.add(domain.name)
        for router in domain.routers:
            reserve(router)
    for domain in domains:
        for router in domain.routers:
            parent.include_router(router)
