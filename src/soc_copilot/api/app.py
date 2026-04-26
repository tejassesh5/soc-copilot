from __future__ import annotations
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.templating import Jinja2Templates

from soc_copilot.config import get_settings
from soc_copilot.db import init_db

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
    except Exception:
        app.state.vector_store = None
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="soc-copilot", version="0.1.0", lifespan=lifespan)

    from soc_copilot.api.routes import alerts, triage
    app.include_router(alerts.router, prefix="/api/alerts", tags=["alerts"])
    app.include_router(triage.router, prefix="/api/alerts", tags=["triage"])

    @app.get("/health")
    async def health():
        return {"status": "ok", "version": "0.1.0"}

    return app
