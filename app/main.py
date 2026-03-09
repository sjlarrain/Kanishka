"""FastAPI app: dashboard, API routers, background poller."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import DATA_DIR
from app.db import init_db
from app.routers import settings, stations, observations
from app.poller import start_poller, stop_poller


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    task = start_poller()
    yield
    stop_poller(task)


app = FastAPI(title="Tempest Weather Station", lifespan=lifespan)

app.include_router(settings.router, prefix="/api/settings", tags=["settings"])
app.include_router(stations.router, prefix="/api/stations", tags=["stations"])
app.include_router(observations.router, prefix="/api/observations", tags=["observations"])


# Dashboard: serve static files from app/static
import os
_static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.isdir(_static_dir):
    app.mount("/static", StaticFiles(directory=_static_dir), name="static")


@app.get("/")
async def index():
    """Serve dashboard."""
    index_path = os.path.join(_static_dir, "index.html")
    if os.path.isfile(index_path):
        return FileResponse(index_path)
    return {"message": "Tempest Weather Station API", "dashboard": "/static/index.html"}
