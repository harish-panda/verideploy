from contextlib import asynccontextmanager

from fastapi import FastAPI

from verideploy.api.routes import router
from verideploy.database import engine
from verideploy.migrations import upgrade_database


@asynccontextmanager
async def lifespan(_: FastAPI):
    upgrade_database()
    yield


app = FastAPI(
    title="VeriDeploy Control Plane",
    version="0.1.0",
    description="Evidence-driven release safety for cloud-native and agentic workloads.",
    lifespan=lifespan,
)
app.include_router(router)


@app.get("/health/live", tags=["health"])
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
def ready() -> dict[str, str]:
    with engine.connect() as connection:
        connection.exec_driver_sql("SELECT 1")
    return {"status": "ready"}
