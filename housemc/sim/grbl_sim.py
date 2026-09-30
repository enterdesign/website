"""A small GRBL 1.1 simulator over TCP (use port ``socket://host:port``).

Models what matters for the streamer: a 127-byte RX buffer, a 16-block planner
(``ok`` only when the line is accepted), timed execution, realtime commands
(? ! ~ Ctrl-X), work-coordinate offsets and the laser state. Hardware state
survives client reconnects, like a real machine.
"""
from __future__ import annotations

import asyncio
import math
import re
import time

from . import SimServer

WORD = re.compile(r"([A-Z])(-?\d*\.?\d+)")
PLANNER = 15
RX = 127


class GrblSim:
    def __init__(self, speed: float = 50.0):
        self.speed = speed            # >1 runs faster than real time
        self.pos = [0.0, 0.0, 0.0]    # machine position
        self.wco = [0.0, 0.0, 0.0]
        self.mode = "Idle"            # Idle Run Hold Alarm
        self.abs = True
        self.motion = 0
        self.feed = 1000.0
        self.spindle_on = False
        self.s = 0.0
        self.inbox: list[str] = []    # received, not yet parsed
        self.planner: list[dict] = []
        self.executed: list[str] = [] # gcode lines finished, in order
        self.max_rx = 0
        self.writers: set[asyncio.StreamWriter] = set()
        self._tasks: list[asyncio.Task] = []

    # -------------------------------------------------------------- server plumbing
    async def serve(self, host: str, port: int) -> SimServer:
        server = await asyncio.start_server(self._client, host, port)
        self._tasks = [asyncio.create_task(self._parser()), asyncio.create_task(self._executor())]
        async def close():
            for t in self._tasks:
                t.cancel()
            self.drop_clients()
        return SimServer(server, close)

    def drop_clients(self) -> None:
        """Simulate the link dying (cable pulled / network drop)."""
        for w in list(self.writers):
            w.close()
        self.writers.clear()
        self.inbox.clear()

    def _send(self, text: str) -> None:
        for w in list(self.writers):
            try:
                w.write((text + "\r\n").encode())
            except Exception:
                self.writers.discard(w)

    async def _client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self.writers.add(writer)
        partial = ""
        try:
            while data := await reader.read(256):
                for ch in data.decode("ascii", "replace"):
                    if ch == "?": self._send(self._status())
                    elif ch == "!": 
                        if self.mode == "Run": self.mode = "Hold"
                    elif ch == "~":
                        if self.mode == "Hold": self.mode = "Run" if self.planner else "Idle"
                    elif ch == "\x18": self._reset()
                    elif ch == "\n":
                        line = partial.strip(); partial = ""
                        if line:
                            self.inbox.append(line)
                            self.max_rx = max(self.max_rx, sum(len(l) + 1 for l in self.inbox))
                    else: partial += ch
        except ConnectionError:
            pass
        finally:
            self.writers.discard(writer)
            writer.close()

    # -------------------------------------------------------------- machine
    def _status(self) -> str:
        mp = ",".join(f"{v:.3f}" for v in self.pos)
        wc = ",".join(f"{v:.3f}" for v in self.wco)
        st = "Hold:0" if self.mode == "Hold" else self.mode
        return f"<{st}|MPos:{mp}|FS:{self.feed:g},{self.s if self.spindle_on else 0:g}|WCO:{wc}>"

    def _reset(self) -> None:
        self.planner.clear(); self.inbox.clear()
        self.mode = "Idle"; self.spindle_on = False
        self._send("\r\nGrbl 1.1h ['$' for help]")

    async def _parser(self) -> None:
        while True:
            await asyncio.sleep(0.001)
            while self.inbox and len(self.planner) < PLANNER and self.mode != "Alarm":
                line = self.inbox.pop(0)
                self._send(self._parse(line))
            if self.mode == "Alarm" and self.inbox:
                self.inbox.pop(0); self._send("error:9")

    def _parse(self, line: str) -> str:
        if len(line) > 80:
            return "error:11"
        if line == "$X":
            self.mode = "Idle"; return "ok"
        if line == "$H":
            self.planner.append({"target": [0.0, 0.0, 0.0], "feed": 2000.0, "src": line, "burn": False})
            return "ok"
        if line.startswith("$J="):
            return self._motion(line[3:], line, jog=True)
        if line.startswith("$"):
            return "ok"
        return self._motion(line, line)

    def _motion(self, body: str, src: str, jog: bool = False) -> str:
        words = [(a, float(b)) for a, b in WORD.findall(body)]
        absolute, motion, wco_set = self.abs, self.motion, False
        target = list(self.planner[-1]["target"] if self.planner else self.pos)
        moved = False
        for a, v in words:
            if a == "G":
                g = round(v * 10) / 10
                if g == 90: absolute = True
                elif g == 91: absolute = False
                elif g in (0, 1, 2, 3): motion = int(g)
                elif g == 10: wco_set = True
                elif g not in (20, 21, 17, 54): pass
            elif a == "M": self.spindle_on = v in (3, 4) if not jog else self.spindle_on
            elif a == "S": self.s = v
            elif a == "F": self.feed = v
        for a, v in words:
            if a in "XYZ":
                i = "XYZ".index(a)
                if wco_set:
                    self.wco[i] = target[i] - v
                elif absolute:
                    target[i] = self.wco[i] + v; moved = True
                else:
                    target[i] += v; moved = True
        if not jog:
            self.abs, self.motion = absolute, motion
        if moved:
            self.planner.append({"target": target, "feed": self.feed if motion else 3000.0,
                                 "src": src, "burn": motion != 0 and self.spindle_on})
            if self.mode == "Idle":
                self.mode = "Run"
        else:
            self.executed.append(src)
        return "ok"

    async def _executor(self) -> None:
        while True:
            if self.mode != "Run" or not self.planner:
                if self.mode == "Run" and not self.planner:
                    self.mode = "Idle"
                await asyncio.sleep(0.005)
                continue
            blk = self.planner[0]
            dist = math.dist(self.pos, blk["target"])
            dur = dist / (max(blk["feed"], 1) / 60) / self.speed
            start, prog, last = list(self.pos), 0.0, time.monotonic()
            while True:
                await asyncio.sleep(0.002)
                now = time.monotonic()
                dt, last = now - last, now
                if self.mode == "Idle" or not self.planner or self.planner[0] is not blk:
                    break                      # reset/flush while executing
                if self.mode == "Hold":
                    continue
                prog += dt
                f = 1.0 if dur == 0 else min(1.0, prog / dur)
                self.pos = [a + (b - a) * f for a, b in zip(start, blk["target"])]
                if f >= 1.0:
                    self.planner.pop(0)
                    self.executed.append(blk["src"])
                    break
            if not self.planner and self.mode == "Run":
                self.mode = "Idle"


async def serve(host: str, port: int, speed: float = 50.0) -> SimServer:
    sim = GrblSim(speed)
    srv = await sim.serve(host, port)
    srv.sim = sim
    return srv
