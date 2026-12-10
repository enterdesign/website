from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from . import snapshot
from .config import DATA_DIR, OFFLINE
from .engine.session import Session
from .meta import load_comps
from .staticdata import load_static

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")

MAX_MSG = 256 * 1024
DEBOUNCE = 0.06  # paczka zdarzeń GEP przychodzi kluczami po kolei: jeden snapshot na paczkę


class Hub:
    def __init__(self, sess: Session):
        self.sess = sess
        self.clients: set[WebSocket] = set()
        self._dirty = asyncio.Event()
        self.ingest_connected = False

    def mark_dirty(self) -> None:
        self._dirty.set()

    async def broadcast(self) -> None:
        data = snapshot.build(self.sess)
        data["ingest_connected"] = self.ingest_connected
        text = json.dumps(data)
        for ws in list(self.clients):
            try:
                await ws.send_text(text)
            except Exception:
                self.clients.discard(ws)

    async def pump(self) -> None:
        while True:
            await self._dirty.wait()
            await asyncio.sleep(DEBOUNCE)
            self._dirty.clear()
            await self.broadcast()


def create_app(session: Session | None = None) -> FastAPI:
    sess = session or Session(load_static(DATA_DIR, OFFLINE), load_comps(DATA_DIR))
    hub = Hub(sess)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        task = asyncio.create_task(hub.pump())
        yield
        task.cancel()

    app = FastAPI(lifespan=lifespan, title="TFT overlay backend")
    app.state.hub = hub

    @app.get("/health")
    def health():
        return {"ok": True, "source": sess.static.source, "comps": len(sess.comps)}

    @app.websocket("/ingest")
    async def ingest(ws: WebSocket):
        await ws.accept()
        hub.ingest_connected = True
        hub.mark_dirty()
        try:
            while True:
                text = await ws.receive_text()
                if len(text) > MAX_MSG:
                    continue
                try:
                    msg = json.loads(text)
                except ValueError:
                    continue
                if isinstance(msg, dict) and sess.ingest(msg):
                    hub.mark_dirty()
        except WebSocketDisconnect:
            pass
        finally:
            hub.ingest_connected = False
            hub.mark_dirty()

    @app.websocket("/ui")
    async def ui(ws: WebSocket):
        await ws.accept()
        hub.clients.add(ws)
        hub.mark_dirty()
        try:
            while True:
                text = await ws.receive_text()
                try:
                    msg = json.loads(text)
                except ValueError:
                    continue
                if isinstance(msg, dict) and msg.get("type") == "select_comp":
                    if sess.select(msg.get("id")):
                        hub.mark_dirty()
        except WebSocketDisconnect:
            pass
        finally:
            hub.clients.discard(ws)

    return app


app = create_app()
