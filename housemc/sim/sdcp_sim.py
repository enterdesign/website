"""Fake Centauri Carbon speaking SDCP v3 over WebSocket (for testing without the printer)."""
from __future__ import annotations

import asyncio
import json
import time

import websockets

from . import SimServer

BOARD = "SIMBOARD0001"


class PrinterSim:
    def __init__(self, speed: float = 20.0, layers: int = 200):
        self.speed, self.total = speed, layers
        self.status, self.layer, self.filename = 0, 0, ""
        self.nozzle = self.bed = 24.0
        self.nozzle_t = self.bed_t = 0.0
        self.commands: list[int] = []

    def tick(self, dt: float) -> None:
        for name, tgt, rate in (("nozzle", self.nozzle_t, 8), ("bed", self.bed_t, 3)):
            cur = getattr(self, name)
            step = rate * dt * self.speed
            setattr(self, name, min(tgt, cur + step) if cur < tgt else max(tgt, cur - step) if tgt else max(24.0, cur - step))
        if self.status == 13:
            self.layer += dt * self.speed
            if self.layer >= self.total:
                self.layer, self.status, self.nozzle_t, self.bed_t = 0, 0, 0, 0

    def status_msg(self) -> dict:
        return {"Status": {
            "CurrentStatus": [0 if self.status == 0 else 1], "TempOfNozzle": round(self.nozzle, 1),
            "TempTargetNozzle": self.nozzle_t, "TempOfHotbed": round(self.bed, 1),
            "TempTargetHotbed": self.bed_t, "TempOfBox": 26.0, "TempTargetBox": 0,
            "CurrenCoord": "0.00,0.00,0.00", "LightStatus": {"SecondLight": 0, "RgbLight": [0, 0, 0]},
            "PrintInfo": {"Status": self.status, "CurrentLayer": int(self.layer),
                          "TotalLayer": self.total, "CurrentTicks": int(self.layer),
                          "TotalTicks": self.total, "Filename": self.filename, "ErrorNumber": 0,
                          "TaskId": "sim", "PrintSpeedPct": 100,
                          "Progress": round(100 * self.layer / self.total)}},
            "MainboardID": BOARD, "TimeStamp": int(time.time()), "Topic": f"sdcp/status/{BOARD}"}

    def handle(self, cmd: int, data: dict) -> dict:
        self.commands.append(cmd)
        ack = 0
        if cmd == 128:
            self.filename, self.layer, self.status = data.get("Filename", "x.gcode"), 0, 13
            self.nozzle_t, self.bed_t = 220.0, 60.0
        elif cmd == 129 and self.status == 13: self.status = 10
        elif cmd == 131 and self.status == 10: self.status = 13
        elif cmd == 130: self.status, self.nozzle_t, self.bed_t = 0, 0, 0
        elif cmd in (129, 131): ack = 1
        out = {"Ack": ack}
        if cmd == 258:
            out["FileList"] = [{"name": "/local/benchy.gcode", "type": 1}, {"name": "/local/bracket.gcode", "type": 1}]
        return out


async def serve(host: str, port: int, speed: float = 20.0) -> SimServer:
    sim = PrinterSim(speed)

    async def handler(ws):
        async def pusher():
            last = time.monotonic()
            while True:
                await asyncio.sleep(0.5)
                now = time.monotonic(); sim.tick(now - last); last = now
                await ws.send(json.dumps(sim.status_msg()))
        task = asyncio.create_task(pusher())
        try:
            async for raw in ws:
                if raw == "ping":
                    await ws.send("pong"); continue
                d = json.loads(raw)["Data"]
                cmd = d["Cmd"]
                if cmd == 0:
                    await ws.send(json.dumps(sim.status_msg()))
                elif cmd == 1:
                    await ws.send(json.dumps({"Attributes": {"Name": "Sim Centauri", "MachineName": "Centauri Carbon (sim)",
                        "MainboardID": BOARD, "FirmwareVersion": "sim-1.0"}, "Topic": f"sdcp/attributes/{BOARD}"}))
                else:
                    resp = sim.handle(cmd, d.get("Data", {}))
                    await ws.send(json.dumps({"Id": "", "Data": {"Cmd": cmd, "Data": resp,
                        "RequestID": d["RequestID"], "MainboardID": BOARD}, "Topic": f"sdcp/response/{BOARD}"}))
        finally:
            task.cancel()

    server = await websockets.serve(handler, host, port)
    srv = SimServer(server)
    srv.sim = sim
    return srv
