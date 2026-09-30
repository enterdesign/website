from __future__ import annotations

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from housemc.core.device import CommandError
from housemc.core.manager import Manager, load_config

WEB = Path(__file__).parent / "web"


def create_app(config_path: str | None = None, config: dict | None = None) -> FastAPI:
    cfg = config if config is not None else load_config(
        config_path or os.environ.get("HOUSEMC_CONFIG", "config.sim.yaml"))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.mgr = mgr = Manager(cfg, asyncio.get_running_loop())
        await mgr.start()
        yield
        await mgr.stop()

    app = FastAPI(title="HouseMC", lifespan=lifespan)

    def device(name: str):
        d = app.state.mgr.devices.get(name)
        if not d:
            raise HTTPException(404, f"no device '{name}'")
        return d

    @app.get("/api/devices")
    async def devices():
        return app.state.mgr.snapshot()

    @app.post("/api/devices/{name}/command")
    async def command(name: str, request: Request):
        body = await request.json()
        try:
            result = await device(name).command(body.get("action", ""), body.get("params") or {})
        except CommandError as e:
            raise HTTPException(400, str(e))
        return {"ok": True, "result": result}

    @app.post("/api/devices/{name}/upload")
    async def upload(name: str, filename: str, request: Request):
        data = await request.body()
        if len(data) > 100_000_000:
            raise HTTPException(413, "file too large")
        try:
            return {"ok": True, "result": await device(name).upload(filename, data)}
        except CommandError as e:
            raise HTTPException(400, str(e))

    @app.websocket("/ws")
    async def ws(sock: WebSocket):
        await sock.accept()
        q = app.state.mgr.subscribe()
        try:
            await sock.send_text(json.dumps({"type": "snapshot", "devices": app.state.mgr.snapshot(), "alerts": app.state.mgr.alerts}))
            while True:
                await sock.send_text(json.dumps(await q.get()))
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            app.state.mgr.unsubscribe(q)

    app.mount("/static", StaticFiles(directory=WEB), name="static")

    @app.get("/")
    async def index():
        return FileResponse(WEB / "index.html")

    return app
