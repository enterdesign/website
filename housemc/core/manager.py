from __future__ import annotations

import asyncio
import importlib
import logging
import pkgutil
from pathlib import Path

import yaml

from housemc import devices as devices_pkg
from housemc import sim as sim_pkg
from .device import REGISTRY, Context, Device

log = logging.getLogger("housemc")


def load_config(path: str | Path) -> dict:
    with open(path) as f:
        return yaml.safe_load(f) or {}


def _import_plugins() -> None:
    for m in pkgutil.iter_modules(devices_pkg.__path__):
        importlib.import_module(f"{devices_pkg.__name__}.{m.name}")


class Manager:
    def __init__(self, cfg: dict, loop: asyncio.AbstractEventLoop):
        _import_plugins()
        self.cfg = cfg
        self.loop = loop
        data_dir = Path(cfg.get("data_dir", "data")).resolve()
        data_dir.mkdir(parents=True, exist_ok=True)
        self.ctx = Context(loop=loop, data_dir=data_dir, publish=self._publish)
        self.devices: dict[str, Device] = {}
        self.subscribers: set[asyncio.Queue] = set()
        self._sim_servers: list = []
        for d in cfg.get("devices", []):
            d = dict(d)
            name, kind = d.pop("name"), d.pop("kind")
            if kind not in REGISTRY:
                raise ValueError(f"unknown device kind '{kind}' for '{name}'")
            self.devices[name] = REGISTRY[kind](name, d, self.ctx)

    async def start(self) -> None:
        # Simulators (only in the config used for testing without hardware).
        for s in self.cfg.get("simulators", []):
            mod = importlib.import_module(f"{sim_pkg.__name__}.{s['kind']}_sim")
            self._sim_servers.append(await mod.serve(s.get("host", "127.0.0.1"), s["port"],
                                                     **s.get("options", {})))
            log.info("simulator %s on port %s", s["kind"], s["port"])
        for dev in self.devices.values():
            try:
                await dev.start()
            except Exception as e:  # one broken device must not take the rest down
                log.exception("device %s failed to start", dev.name)
                dev.set_state(error=str(e))

    async def stop(self) -> None:
        for dev in self.devices.values():
            try:
                await dev.stop()
            except Exception:
                log.exception("device %s failed to stop", dev.name)
        for srv in self._sim_servers:
            await srv.aclose()

    def snapshot(self) -> dict:
        return {n: {"kind": d.kind, "label": d.label, "state": dict(d.state)}
                for n, d in self.devices.items()}

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        self.subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self.subscribers.discard(q)

    def _publish(self, name: str, state: dict) -> None:
        msg = {"type": "state", "device": name, "state": state}
        for q in list(self.subscribers):
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                pass  # slow client; it gets the next update
