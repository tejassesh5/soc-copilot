from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from soc_copilot.config import get_settings
from soc_copilot.db import init_db

log = structlog.get_logger()

TEMPLATES = Jinja2Templates(
    directory=str(Path(__file__).parent.parent / "web" / "templates")
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    Path("data").mkdir(exist_ok=True)
    app.state.db = await init_db(settings.db_url)
    app.state.settings = settings
    app.state.templates = TEMPLATES

    from soc_copilot.enricher.store import AlertStore
    try:
        vs = AlertStore(host=settings.qdrant_host, port=settings.qdrant_port)
        await asyncio.wait_for(vs.ensure_collection(), timeout=5)
        app.state.vector_store = vs
        log.info("qdrant.connected")
    except Exception as e:
        log.warning("qdrant.unavailable", error=str(e))
        app.state.vector_store = None

    log.info("startup.complete")
    yield
    log.info("shutdown")


def create_app() -> FastAPI:
    app = FastAPI(title="soc-copilot", version="0.1.0", lifespan=lifespan)

    static_dir = Path(__file__).parent.parent / "web" / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    from soc_copilot.api.routes import alerts, triage
    app.include_router(alerts.router, prefix="/api/alerts", tags=["alerts"])
    app.include_router(triage.router, prefix="/api/alerts", tags=["triage"])

    @app.get("/health")
    async def health():
        return {"status": "ok", "version": "0.1.0"}

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request):
        return app.state.templates.TemplateResponse("index.html", {"request": request})

    @app.get("/alerts/{alert_id}", response_class=HTMLResponse)
    async def alert_detail(alert_id: str, request: Request):
        return app.state.templates.TemplateResponse(
            "alert_detail.html", {"request": request, "alert_id": alert_id}
        )

    return app


app = create_app()
