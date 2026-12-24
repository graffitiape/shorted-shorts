from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import brand, candidates, clips, instagram, jobs, posts, subtitles, system, videos
from app.db.session import SessionLocal
from app.models import BrandSettings
from app.services.logging import configure_logging
from app.services.storage import ensure_storage
from app.settings import get_settings


settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_storage(settings)
    configure_logging(settings)
    with SessionLocal() as db:
        if not db.get(BrandSettings, "default"):
            db.add(BrandSettings(id="default"))
            try:
                db.commit()
            except Exception:
                db.rollback()
    yield


app = FastAPI(
    title="Media Hub",
    version="0.1.0",
    docs_url="/api/docs" if settings.app_env == "development" else None,
    openapi_url="/api/openapi.json" if settings.app_env == "development" else None,
    lifespan=lifespan,
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

for router in (system.router, videos.router, candidates.router, clips.router, jobs.router, brand.router, instagram.router, posts.router, subtitles.router):
    app.include_router(router, prefix="/api/v1")


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    if isinstance(exc.detail, dict) and "code" in exc.detail:
        detail = exc.detail
    else:
        detail = {"code": "http_error", "message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content={"error": detail})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    message = str(first.get("msg", "The submitted data is invalid."))
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "validation_error", "message": message}},
    )


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


class SPAStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope):
        try:
            response = await super().get_response(path, scope)
        except StarletteHTTPException as error:
            if error.status_code != 404 or path.startswith("api/") or "." in Path(path).name:
                raise
            return await super().get_response("index.html", scope)
        if response.status_code == 404 and not path.startswith("api/") and "." not in Path(path).name:
            return await super().get_response("index.html", scope)
        return response


if settings.frontend_dist.exists():
    app.mount("/", SPAStaticFiles(directory=settings.frontend_dist, html=True), name="frontend")
else:
    @app.get("/")
    def frontend_not_built() -> FileResponse | JSONResponse:
        index = Path(settings.frontend_dist) / "index.html"
        if index.exists():
            return FileResponse(index)
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "frontend_not_built",
                    "message": "The frontend has not been built. Run: make build",
                }
            },
        )
