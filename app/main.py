"""Ponto de entrada da aplicação FastAPI HOMIVA."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import STATIC_DIR
from app.database import init_db
from app.routers import auth, categories, profile, quotes, reviews, services


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Inicializa schema SQLite e seed idempotente na subida do servidor."""
    init_db(seed=True)
    yield


def create_app() -> FastAPI:
    """Fábrica da aplicação FastAPI configurada com API RESTful e front-end estático."""
    app = FastAPI(
        title="HOMIVA API",
        description="Plataforma para conectar clientes e prestadores de serviços residenciais.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.include_router(auth.router)
    app.include_router(profile.router)
    app.include_router(categories.router)
    app.include_router(services.router)
    app.include_router(quotes.router)
    app.include_router(reviews.router)

    @app.get("/api/health", tags=["Sistema"])
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "homiva"}

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    return app


app = create_app()
