"""HTTP front of the gateway. Run from the project root with Uvicorn."""
import asyncio
import hmac
import os
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field

from . import settings
from .db import Store
from .engine import COMMANDS, Engine

cfg = settings.load()
store = Store(settings.resolve(cfg["gateway"]["db_path"]))
engine = Engine(cfg, store)

# A pre-shared token protects telemetry, status, experiments, and actuator commands.
# Fail closed when the token is absent or too short.
API_TOKEN = os.environ.get("GRID_SENTINEL_API_TOKEN", "").strip()
MIN_API_TOKEN_LENGTH = 32


def require_api_token(x_grid_sentinel_token: str | None = Header(default=None)):
    """Reject requests unless they carry the configured pre-shared gateway token."""
    if len(API_TOKEN) < MIN_API_TOKEN_LENGTH:
        raise HTTPException(
            status_code=503,
            detail="Gateway API authentication is not configured. Set GRID_SENTINEL_API_TOKEN to a random value of at least 32 characters.",
        )
    if not x_grid_sentinel_token or not hmac.compare_digest(x_grid_sentinel_token, API_TOKEN):
        raise HTTPException(status_code=401, detail="Missing or invalid gateway API token.")


class Telemetry(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    node_id: Literal["A", "B"]
    seq: int = Field(ge=0)
    uptime_ms: int = Field(ge=0)
    bus_v: float = Field(ge=0, le=30)
    current_a: float = Field(ge=-5, le=5)
    power_w: float = Field(ge=-150, le=150)
    vsense_v: float | None = Field(default=None, ge=0, le=30)
    relay_on: bool | None = None
    rssi: int | None = Field(default=None, ge=-127, le=0)
    fw: str | None = Field(default=None, max_length=64)


class CommandIn(BaseModel):
    node_id: Literal["A", "B"] = "B"
    command: Literal["relay_on", "relay_off", "buzzer_on", "buzzer_off"]
    text: str = Field(default="", max_length=32)


class ExperimentIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    scenario: Literal["normal", "physical_fault", "fdi", "drift", "replay", "interruption"] = "normal"
    node: Literal["A", "B"] = "A"
    field: Literal["bus_v", "current_a", "vsense_v"] = "current_a"
    params: dict = Field(default_factory=dict)


async def watchdog():
    while True:
        await asyncio.sleep(1)
        engine.tick()


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(watchdog())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="GridSentinel Edge gateway", lifespan=lifespan)


@app.get("/health")
def health():
    # Keep liveness public; do not expose telemetry or control state here.
    return {"ok": True, "auth_configured": len(API_TOKEN) >= MIN_API_TOKEN_LENGTH}


@app.post("/telemetry", dependencies=[Depends(require_api_token)])
def telemetry(t: Telemetry):
    engine.ingest(t.model_dump())
    return {"ok": True}


@app.get("/command/{node_id}", dependencies=[Depends(require_api_token)])
def next_command(node_id: Literal["A", "B"]):
    return store.next_command(node_id) or {"id": 0, "command": "none", "text": ""}


@app.post("/command/{cmd_id}/ack", dependencies=[Depends(require_api_token)])
def ack(cmd_id: int = Path(gt=0)):
    store.ack_command(cmd_id)
    return {"ok": True}


@app.post("/command", dependencies=[Depends(require_api_token)])
def new_command(c: CommandIn):
    if c.command not in COMMANDS:
        raise HTTPException(422, f"command must be one of {sorted(COMMANDS)}")
    return {"id": store.queue_command(c.node_id, c.command, c.text)}


@app.get("/status", dependencies=[Depends(require_api_token)])
def status():
    return engine.status()


@app.post("/experiment/start", dependencies=[Depends(require_api_token)])
def experiment_start(e: ExperimentIn):
    try:
        return {"id": engine.start_experiment(e.name, e.scenario, e.node, e.field, e.params)}
    except ValueError as err:
        raise HTTPException(422, str(err))


@app.post("/experiment/stop", dependencies=[Depends(require_api_token)])
def experiment_stop():
    engine.stop_experiment()
    return {"ok": True}
