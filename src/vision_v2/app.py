"""Standalone lean FastAPI app for Raspberry Pi 4 headless simulation (zero legacy imports)."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse

from .api import router as v2_quantity_router
from .sim_api import router as v2_sim_router

STATIC_DASHBOARD = Path(__file__).resolve().parents[1] / "system" / "app" / "static" / "v2_quantity.html"


def create_v2_app() -> FastAPI:
    application = FastAPI(
        title="Smart Vision Carousel V2 (Headless Pi 4 Simulator)",
        version="2.0.0",
    )
    application.include_router(v2_quantity_router)
    application.include_router(v2_sim_router)

    @application.get("/", response_class=HTMLResponse)
    @application.get("/v2-quantity", response_class=HTMLResponse)
    async def serve_dashboard():
        return FileResponse(str(STATIC_DASHBOARD))

    return application


app = create_v2_app()
