"""FastAPI service and static grocery portal for the synthetic catalogue.

Run the portal with::

    python portal.py

The API is versioned under ``/api/v1`` and the storefront is served from
``web/``.  The service is intentionally a single-process reference
implementation; see the README for the production scaling path.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import find_project_root, load_config
from .engine import SearchEngine
from .service import AVAILABILITY_LABELS, SORT_OPTIONS, SYNTHETIC_DISCLAIMER, SearchService

logger = logging.getLogger("thelawala.search.api")

MAX_PAGE_SIZE = 60


class EngineRuntime:
    """Lazily build the engine once and expose a thread-safe service handle."""

    def __init__(
        self,
        project_root: Path,
        semantic: bool | None = None,
    ) -> None:
        self.project_root = project_root
        self.semantic = semantic
        self.started_at = time.time()
        self._lock = threading.Lock()
        self._service: SearchService | None = None
        self._error: str | None = None
        self._build_ms: float | None = None

    @property
    def error(self) -> str | None:
        return self._error

    def peek_service(self) -> SearchService | None:
        return self._service

    def get_service(self) -> SearchService:
        service = self._service
        if service is not None:
            return service

        with self._lock:
            if self._service is not None:
                return self._service
            started = time.perf_counter()
            try:
                engine = SearchEngine.from_config(
                    project_root=self.project_root,
                    semantic=self.semantic,
                )
                self._service = SearchService(engine)
                self._build_ms = (time.perf_counter() - started) * 1000.0
                self._error = None
                logger.info(
                    "search engine ready in %.1f ms (%s products)",
                    self._build_ms,
                    len(engine.catalog.products),
                )
                return self._service
            except Exception as exc:  # retain the real error for /health
                self._error = f"{type(exc).__name__}: {exc}"
                logger.exception("search engine failed to initialise")
                raise

    def health(self) -> dict[str, Any]:
        service = self._service
        engine = service.engine if service else None
        status = "ok" if service else ("degraded" if self._error else "starting")
        payload: dict[str, Any] = {
            "status": status,
            "api_version": "v1",
            "service_version": __version__,
            "uptime_seconds": round(time.time() - self.started_at, 2),
            "engine_loaded": service is not None,
            "build_ms": round(self._build_ms, 2) if self._build_ms is not None else None,
            "startup_error": self._error,
            "synthetic": True,
            "disclaimer": SYNTHETIC_DISCLAIMER,
        }
        if engine is not None:
            payload["catalog"] = {
                "products": len(engine.catalog.products),
                "brands": len(engine.catalog.brands),
                "categories": len(engine.catalog.categories),
                "missing_inventory": engine.catalog.audit.get("missing_inventory"),
                "discontinued": engine.catalog.audit.get("discontinued"),
            }
            payload["retrievers"] = engine.retriever_status
        return payload


def create_app(
    project_root: str | Path | None = None,
    semantic: bool | None = None,
    web_dir: str | Path | None = None,
    warm_engine: bool = True,
) -> FastAPI:
    root = Path(project_root).resolve() if project_root else find_project_root(Path(__file__))
    config = load_config(project_root=root)
    if semantic is None:
        semantic = _semantic_from_env()
    runtime = EngineRuntime(root, semantic=semantic)
    static_dir = Path(web_dir).resolve() if web_dir else root / "web"

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.runtime = runtime
        app.state.config = config
        if warm_engine:
            try:
                await asyncio.to_thread(runtime.get_service)
            except Exception:
                # Keep the server up so /health and the static UI can explain
                # the failure; search endpoints will retry the build and return
                # a 503 if it still fails.
                pass
        yield

    app = FastAPI(
        title="Thelawala Grocery Search API",
        description=(
            "Hybrid grocery search over a synthetic catalogue. "
            "This is a reference service, not a production store."
        ),
        version=__version__,
        lifespan=lifespan,
    )
    app.state.runtime = runtime
    app.state.config = config

    app.add_middleware(GZipMiddleware, minimum_size=500)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "Server-Timing"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        request.state.request_id = request_id
        started = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        response.headers["X-Request-ID"] = request_id
        response.headers["Server-Timing"] = f"app;dur={elapsed_ms:.1f}"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        logger.info(
            "%s %s %s %.1fms request_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
            request_id,
        )
        return response

    def get_service(request: Request) -> SearchService:
        try:
            return request.app.state.runtime.get_service()
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail=f"Search engine unavailable: {type(exc).__name__}: {exc}",
            ) from exc

    def request_id(request: Request) -> str:
        return getattr(request.state, "request_id", "")

    @app.get("/health", tags=["operations"], include_in_schema=False)
    @app.get("/api/v1/health", tags=["operations"])
    def health(request: Request) -> dict[str, Any]:
        payload = request.app.state.runtime.health()
        payload["request_id"] = request_id(request)
        return payload

    @app.get("/api/v1/health/live", tags=["operations"])
    def health_live() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/api/v1/health/ready", tags=["operations"])
    def health_ready(request: Request) -> JSONResponse:
        service = request.app.state.runtime.peek_service()
        if service is None:
            return JSONResponse(
                status_code=503,
                content={
                    "status": "not_ready",
                    "startup_error": request.app.state.runtime.error,
                    "request_id": request_id(request),
                },
            )
        return JSONResponse(
            status_code=200,
            content={"status": "ready", "request_id": request_id(request)},
        )

    @app.get("/api/v1/meta", tags=["catalogue"])
    def meta(request: Request) -> dict[str, Any]:
        service = get_service(request)
        payload = service.meta()
        payload["request_id"] = request_id(request)
        return payload

    @app.get("/api/v1/categories", tags=["catalogue"])
    def categories(request: Request) -> dict[str, Any]:
        service = get_service(request)
        return {
            "categories": service.categories(),
            "request_id": request_id(request),
        }

    @app.get("/api/v1/search", tags=["search"])
    def search(
        request: Request,
        q: str = Query("", max_length=200, description="Free-text grocery query"),
        page: int = Query(1, ge=1),
        page_size: int = Query(24, ge=1, le=MAX_PAGE_SIZE),
        category: list[str] | None = Query(default=None),
        brand: list[str] | None = Query(default=None),
        availability: list[str] | None = Query(default=None),
        min_price: float | None = Query(default=None, ge=0),
        max_price: float | None = Query(default=None, ge=0),
        sort: str = Query("relevance"),
        private_label: bool = Query(False),
    ) -> dict[str, Any]:
        if min_price is not None and max_price is not None and min_price > max_price:
            raise HTTPException(status_code=400, detail="min_price must be <= max_price")
        if sort not in SORT_OPTIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown sort '{sort}'. Choose one of: {sorted(SORT_OPTIONS)}",
            )
        availability_values = _split_values(availability)
        invalid = sorted(set(availability_values) - set(AVAILABILITY_LABELS))
        if invalid:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Unknown availability value(s): {invalid}. "
                    f"Choose from: {sorted(AVAILABILITY_LABELS)}"
                ),
            )

        service = get_service(request)
        payload = service.search(
            query=q,
            page=page,
            page_size=page_size,
            categories=_split_values(category),
            brands=_split_values(brand),
            availability=availability_values,
            min_price=min_price,
            max_price=max_price,
            sort=sort,
            private_label_only=private_label,
        )
        payload["request_id"] = request_id(request)
        return payload

    @app.get("/api/v1/suggest", tags=["search"])
    def suggest(
        request: Request,
        q: str = Query("", max_length=100),
        limit: int = Query(6, ge=1, le=10),
    ) -> dict[str, Any]:
        service = get_service(request)
        payload = service.suggest(q, limit=limit)
        payload["request_id"] = request_id(request)
        return payload

    @app.get("/api/v1/products/{sku}", tags=["catalogue"])
    def product(request: Request, sku: str) -> dict[str, Any]:
        service = get_service(request)
        payload = service.product(sku)
        if payload is None:
            raise HTTPException(status_code=404, detail=f"Unknown or discontinued SKU: {sku}")
        payload["request_id"] = request_id(request)
        payload["synthetic"] = True
        payload["disclaimer"] = SYNTHETIC_DISCLAIMER
        return payload

    @app.get("/", include_in_schema=False)
    def index() -> Any:
        index_path = static_dir / "index.html"
        if index_path.exists():
            return FileResponse(index_path)
        return JSONResponse(
            status_code=200,
            content={
                "message": "Thelawala search API is running, but the portal UI is not installed.",
                "docs": "/docs",
                "health": "/api/v1/health",
            },
        )

    @app.get("/favicon.svg", include_in_schema=False)
    def favicon() -> Any:
        icon_path = static_dir / "favicon.svg"
        if icon_path.exists():
            return FileResponse(icon_path, media_type="image/svg+xml")
        raise HTTPException(status_code=404, detail="favicon not found")

    if static_dir.exists():
        app.mount("/assets", StaticFiles(directory=static_dir), name="assets")

    return app


def _split_values(values: list[str] | None) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for value in values or []:
        for part in str(value).split(","):
            item = part.strip()
            if not item:
                continue
            key = item.lower()
            if key in seen:
                continue
            seen.add(key)
            output.append(item)
    return output


def _semantic_from_env() -> bool | None:
    value = os.getenv("THELAWALA_SEMANTIC", "").strip().lower()
    if value in {"0", "false", "off", "no"}:
        return False
    if value in {"1", "true", "on", "yes"}:
        return True
    return None


def run(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run the Thelawala grocery portal/API")
    parser.add_argument("--host", default=os.getenv("THELAWALA_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("THELAWALA_PORT", "8000")))
    parser.add_argument("--reload", action="store_true", help="Reload on source changes")
    parser.add_argument("--no-semantic", action="store_true", help="Disable multilingual E5")
    parser.add_argument("--root", default=None, help="Project root (defaults to auto-detect)")
    args = parser.parse_args(argv)

    if args.no_semantic:
        os.environ["THELAWALA_SEMANTIC"] = "0"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    if args.reload:
        uvicorn.run(
            "thelawala_search.api:app",
            host=args.host,
            port=args.port,
            reload=True,
        )
        return

    app = create_app(
        project_root=args.root,
        semantic=_semantic_from_env(),
    )
    uvicorn.run(app, host=args.host, port=args.port)


# This import target is used by ``uvicorn thelawala_search.api:app`` and by
# ``python -m thelawala_search.api``.
app = create_app()


if __name__ == "__main__":
    run()
