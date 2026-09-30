from __future__ import annotations

import asyncio
import json
import importlib
import logging
import time
import pkgutil
from pathlib import Path

import yaml

from housemc import devices as devices_pkg
from housemc import sim as sim_pkg
from .debug import DebugLog
from .device import REGISTRY, CommandError, Device, Context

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
        self.debug = DebugLog(loop, data_dir / "debug.log", self._broadcast)
        self.ctx = Context(loop=loop, data_dir=data_dir, publish=self._publish,
                           debug=self.debug.add)
        self.devices: dict[str, Device] = {}
        self.subscribers: set[asyncio.Queue] = set()
        self._sim_servers: list = []
        self._prev: dict[str, dict] = {}
        self.alerts: list[dict] = []
        self.rules = cfg.get("safety_rules", [])
        self._tasks: set[asyncio.Task] = set()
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
        self.debug.close()

    async def execute(self, name: str, action: str, params: dict, source: str = "gui"):
        """Run a device command, with the request, result and timing in the debug trace."""
        dev = self.devices[name]
        t0 = time.monotonic()
        self.debug.add(name, "cmd", f"{source} > {action} {json.dumps(params) if params else ''}".rstrip())
        try:
            result = await dev.command(action, params)
        except Exception as e:
            self.debug.add(name, "error", f"{action} failed after {(time.monotonic() - t0) * 1000:.0f} ms: {e}")
            raise
        extra = f" -> {json.dumps(result, default=str)}" if result is not None else ""
        self.debug.add(name, "cmd", f"{action} ok ({(time.monotonic() - t0) * 1000:.0f} ms){extra}")
        return result

    def snapshot(self) -> dict:
        return {n: {"kind": d.kind, "label": d.label, "state": dict(d.state)}
                for n, d in self.devices.items()}

    def alert(self, text: str) -> None:
        log.error("ALERT: %s", text)
        self.debug.add("system", "error", f"ALERT {text}")
        a = {"time": time.time(), "text": text}
        self.alerts = (self.alerts + [a])[-20:]
        self._broadcast({"type": "alert", "alert": a})

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        self.subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self.subscribers.discard(q)

    def _publish(self, name: str, state: dict) -> None:
        prev, self._prev[name] = self._prev.get(name, {}), state
        if "connected" in state and prev.get("connected") != state["connected"]:
            self.debug.add(name, "event", "link UP" if state["connected"] else
                           f"link DOWN ({state.get('message') or state.get('error_text') or ''})")
        self._broadcast({"type": "state", "device": name, "state": state})
        dev = self.devices[name]
        for rule in self.rules:
            when = rule["when"]
            if when["device"] != name:
                continue
            # Triggers when the link goes up->down while the device was busy.
            if (when.get("event", "disconnected") == "disconnected"
                    and prev.get("connected") and not state.get("connected")
                    and (not when.get("while_busy", True) or dev.is_busy(prev))):
                self.alert(f"{dev.label}: connection lost during a job - "
                           f"running safety rule '{rule.get('name', name)}'")
                t = asyncio.get_running_loop().create_task(self._run_actions(rule))
                self._tasks.add(t)
                t.add_done_callback(self._tasks.discard)

    async def _run_actions(self, rule: dict) -> None:
        for act in rule.get("then", []):
            dev = self.devices[act["device"]]
            for attempt in range(1, 6):
                try:
                    await self.execute(act["device"], act["action"], act.get("params") or {}, "safety")
                    self.alert(f"Safety rule: {dev.label} -> {act['action']} done")
                    break
                except Exception as e:
                    if attempt == 5:
                        self.alert(f"Safety rule FAILED: could not {act['action']} {dev.label} "
                                   f"({e}). Do it manually!")
                    else:
                        await asyncio.sleep(1.5)

    def _broadcast(self, msg: dict) -> None:
        for q in list(self.subscribers):
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                pass  # slow client; it gets the next update
