"""FastAPI application entrypoint for AgriOptima AI."""

from contextlib import asynccontextmanager

import numpy as np
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_experiments import router as experiments_router
from app.api.routes_scenarios import router as scenarios_router
from app.api.routes_simulation import router as simulation_router
from app.api.ws_simulation import router as ws_router
from app.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and tear down backend resources."""
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Interactive Smart Irrigation Optimization backend supporting "
        "Bacterial Foraging Optimization (BFO) and Genetic Algorithm (GA)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(scenarios_router, prefix=settings.api_prefix)
app.include_router(simulation_router, prefix=settings.api_prefix)
app.include_router(experiments_router, prefix=settings.api_prefix)
app.include_router(ws_router)


@app.get("/", tags=["system"])
async def root_info() -> dict:
    """Root metadata endpoint for platform probes."""
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "health": f"{settings.api_prefix}/health",
        "docs": "/docs",
    }


@app.get(f"{settings.api_prefix}/health", tags=["system"])
async def health_check() -> dict:
    """Return service health and runtime library versions."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "numpy_version": np.__version__,
        "num_zones": settings.num_zones,
        "default_max_evaluations": settings.default_max_evaluations,
    }
