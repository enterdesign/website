"""Elegoo Centauri Carbon (and other SDCP v3 printers) over WebSocket.

The printer serves ws://<ip>:3030/websocket with no authentication. We keep one
connection open, ask for status, and normalise the reply for the GUI.
Command codes follow the community documentation for the Centauri Carbon:
0 status, 1 attributes, 128 start, 129 pause, 130 cancel, 131 resume, 258 list files.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid

import websockets

from housemc.core.device import CommandError, Device, register

log = logging.getLogger("housemc.sdcp")

PRINT_STATUS = {0: "idle", 5: "pausing", 8: "preparing", 9: "starting", 10: "paused",
                13: "printing", 20: "resuming"}
CMD = {"status": 0, "attributes": 1, "start": 128, "pause": 129, "cancel": 130,
       "resume": 131, "list_files": 258}


def normalise(status: dict) -> dict:
    info = status.get("PrintInfo") or {}
    code = info.get("Status", 0)
    total = info.get("TotalLayer") or 0
    return {
        "print_state": PRINT_STATUS.get(code, f"status {code}"),
        "progress": info.get("Progress") if info.get("Progress") is not None else
                    (round(100 * (info.get("CurrentLayer", 0)) / total, 1) if total else 0),
        "layer": info.get("CurrentLayer", 0), "total_layers": total,
        "filename": info.get("Filename", ""), "speed_pct": info.get("PrintSpeedPct"),
        "nozzle": status.get("TempOfNozzle"), "nozzle_target": status.get("TempTargetNozzle"),
        "bed": status.get("TempOfHotbed"), "bed_target": status.get("TempTargetHotbed"),
        "chamber": status.get("TempOfBox"), "chamber_target": status.get("TempTargetBox"),
        "error": info.get("ErrorNumber") or None,
    }


@register("sdcp")
class SdcpPrinter(Device):
    """config: host, port (3030), path (/websocket), poll (seconds)"""

    @staticmethod
    def is_busy(state: dict) -> bool:
        return state.get("print_state") in ("printing", "paused", "preparing", "starting",
                                            "pausing", "resuming")

    async def start(self) -> None:
        self.set_state(connected=False, print_state="offline")
        self._ws = None
        self._mainboard = ""
        self._waiters: dict[str, asyncio.Future] = {}
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass

    @property
    def url(self) -> str:
        c = self.config
        return f"ws://{c['host']}:{c.get('port', 3030)}{c.get('path', '/websocket')}"

    async def _run(self) -> None:
        backoff = 1.0
        while True:
            try:
                async with websockets.connect(self.url, ping_interval=None, open_timeout=5,
                                              max_size=2**22) as ws:
                    self._ws, backoff = ws, 1.0
                    self.log("event", f"connected {self.url}")
                    self.set_state(connected=True, error_text=None, url=self.url)
                    await self._send(CMD["attributes"])
                    await self._send(CMD["status"])
                    poller = asyncio.create_task(self._poll(ws))
                    try:
                        async for msg in ws:
                            self._on_message(msg)
                    finally:
                        poller.cancel()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                log.debug("printer link: %s", e)
                self.log("event", f"link error: {e}")
                self.set_state(error_text=str(e))
            self._ws = None
            self.set_state(connected=False, print_state="offline")
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 15)

    async def _poll(self, ws) -> None:
        # The printer closes idle sockets after ~60 s; status polling doubles as keep-alive.
        while True:
            await asyncio.sleep(self.config.get("poll", 4))
            await self._send(CMD["status"])

    async def _send(self, cmd: int, data: dict | None = None) -> str:
        if self._ws is None:
            raise CommandError("printer is offline")
        rid = uuid.uuid4().hex
        payload = json.dumps({
            "Id": "", "Data": {"Cmd": cmd, "Data": data or {}, "RequestID": rid,
                               "MainboardID": self._mainboard,
                               "TimeStamp": int(time.time() * 1000), "From": 1}})
        self.log("poll" if cmd in (0, 1) else "tx", payload)
        await self._ws.send(payload)
        return rid

    def _on_message(self, msg) -> None:
        if isinstance(msg, bytes) or msg == "pong":
            return
        try:
            obj = json.loads(msg)
        except ValueError:
            return
        topic = obj.get("Topic", "")
        self.log("poll" if topic.startswith(("sdcp/status/", "sdcp/attributes/")) else "rx", str(msg))
        if "MainboardID" in obj and not self._mainboard:
            self._mainboard = obj["MainboardID"]
        if topic.startswith("sdcp/status/") and "Status" in obj:
            self.set_state(**normalise(obj["Status"]))
        elif topic.startswith("sdcp/attributes/") and "Attributes" in obj:
            a = obj["Attributes"]
            self._mainboard = a.get("MainboardID", self._mainboard)
            self.set_state(printer_name=a.get("Name"), model=a.get("MachineName"),
                           firmware=a.get("FirmwareVersion"))
        elif topic.startswith("sdcp/response/"):
            data = obj.get("Data", {})
            fut = self._waiters.pop(data.get("RequestID", ""), None)
            if fut and not fut.done():
                fut.set_result(data)

    async def _request(self, cmd: int, data: dict | None = None):
        rid = uuid.uuid4().hex
        fut = asyncio.get_running_loop().create_future()
        self._waiters[rid] = fut
        if self._ws is None:
            raise CommandError("printer is offline")
        payload = json.dumps({
            "Id": "", "Data": {"Cmd": cmd, "Data": data or {}, "RequestID": rid,
                               "MainboardID": self._mainboard,
                               "TimeStamp": int(time.time() * 1000), "From": 1}})
        self.log("tx", payload)
        await self._ws.send(payload)
        try:
            resp = await asyncio.wait_for(fut, 8)
        except asyncio.TimeoutError:
            self._waiters.pop(rid, None)
            raise CommandError("printer did not answer")
        ack = (resp.get("Data") or {}).get("Ack", 0)
        if ack:
            raise CommandError(f"printer refused (Ack={ack})")
        return resp.get("Data", {})

    async def command(self, action: str, params: dict):
        if action == "refresh":
            await self._send(CMD["status"])
        elif action in ("pause", "resume", "cancel"):
            await self._request(CMD[action])
        elif action == "list_files":
            d = await self._request(CMD["list_files"], {"Url": params.get("path", "/local")})
            return d.get("FileList", [])
        elif action == "start":
            name = params.get("filename")
            if not name:
                raise CommandError("filename required")
            # Payload per community docs; verify on your firmware before relying on it.
            await self._request(CMD["start"], {"Filename": name, "StartLayer": 0,
                                               "Calibration_switch": 0, "PrintPlatformType": 0,
                                               "Tlp_Switch": 0})
        else:
            raise CommandError(f"unknown action '{action}'")
        return None
