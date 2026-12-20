from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import health, recipes, recordings
from app.services.database import get_db_service
from app.services.seed_data import get_initial_seed_recipes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("andaaz-se")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.ensure_dirs()
    db = get_db_service()
    if db.count_recipes() == 0:
        logger.info("Seeding initial heirloom family recipes...")
        for sample in get_initial_seed_recipes():
            db.save_recipe(sample)
    logger.info("Andaaz Se API ready (db=%s)", db.backend)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Andaaz Se API",
        description="AI-powered traditional family recipe documentation platform orchestrated with Strands Agents.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    app.include_router(health.router)
    app.include_router(recordings.router)
    app.include_router(recipes.router)

    @app.get("/")
    def root():
        return {
            "app": "Andaaz Se",
            "tagline": "Recipes aren't just measured. They're felt, seen, and passed down.",
            "docs": "/docs",
        }

    return app


app = create_app()
