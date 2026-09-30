"""Crash-safe G-code job storage and resume logic for the GRBL laser.

Every uploaded program is stored on disk (cleaned, one command per line) with a
small JSON file recording how many lines the controller has acknowledged. If the
network, USB link or the Pi itself dies mid-job, the job can be resumed from
that line, after re-creating the machine state (units, position, feed, laser).
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

MAX_LINE = 79  # GRBL rejects lines over 80 characters (error:11)

ACTIVE = ("running", "paused")
RESUMABLE = ("interrupted", "error", "cancelled")

_COMMENT_PAREN = re.compile(r"\([^)]*\)")
_WORD = re.compile(r"([A-Z])(-?\d*\.?\d+)")


class GcodeError(ValueError):
    pass


def clean_gcode(text: str) -> list[str]:
    """Strip comments/whitespace, uppercase, drop empty lines and '%'.
    Whitespace is removed because GRBL ignores it and the shorter lines stream faster."""
    out = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = _COMMENT_PAREN.sub("", raw.split(";", 1)[0])
        line = re.sub(r"\s+", "", line).upper()
        if not line or line == "%":
            continue
        if len(line) > MAX_LINE:
            raise GcodeError(f"line {n} is {len(line)} characters, GRBL's limit is {MAX_LINE}")
        out.append(line)
    if not out:
        raise GcodeError("no G-code commands found")
    return out


@dataclass
class Job:
    id: str
    name: str
    total: int
    created: float
    acked: int = 0
    state: str = "queued"  # queued running paused done error interrupted cancelled
    error: str | None = None
    started: float | None = None
    finished: float | None = None

    @property
    def percent(self) -> float:
        return round(100.0 * self.acked / self.total, 1) if self.total else 0.0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["percent"] = self.percent
        return d


class JobStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._lines: dict[str, list[str]] = {}

    def add(self, name: str, text: str) -> Job:
        lines = clean_gcode(text)
        job = Job(id=f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}",
                  name=name, total=len(lines), created=time.time())
        d = self.root / job.id
        d.mkdir()
        (d / "program.gcode").write_text("\n".join(lines) + "\n")
        self.save(job)
        self._lines[job.id] = lines
        return job

    def lines(self, job_id: str) -> list[str]:
        if job_id not in self._lines:
            self._lines[job_id] = (self.root / job_id / "program.gcode").read_text().split("\n")[:-1]
        return self._lines[job_id]

    def save(self, job: Job) -> None:
        path = self.root / job.id / "job.json"
        tmp = path.with_suffix(".tmp")
        with open(tmp, "w") as f:
            json.dump(asdict(job), f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)  # atomic: a power cut leaves either the old or the new file

    def get(self, job_id: str) -> Job | None:
        try:
            return Job(**json.loads((self.root / job_id / "job.json").read_text()))
        except (OSError, ValueError, TypeError):
            return None

    def list(self, limit: int = 30) -> list[Job]:
        jobs = [j for p in self.root.iterdir() if p.is_dir() and (j := self.get(p.name))]
        return sorted(jobs, key=lambda j: j.created, reverse=True)[:limit]

    def delete(self, job_id: str) -> None:
        d = self.root / job_id
        if d.is_dir():
            for f in d.iterdir():
                f.unlink()
            d.rmdir()
        self._lines.pop(job_id, None)

    def recover(self) -> list[Job]:
        """Called at startup: anything that was running when we died is 'interrupted'."""
        out = []
        for j in self.list(limit=10_000):
            if j.state in ACTIVE:
                j.state, j.error = "interrupted", "Pi/controller restarted during job"
                self.save(j)
                out.append(j)
        return out


def resume_prelude(done_lines: list[str]) -> tuple[list[str], list[str]]:
    """Rebuild the modal machine state reached after executing ``done_lines``.

    Returns (commands, warnings). The commands: set units/distance mode, move to the
    last position with the laser off, restore feed rate and spindle mode/power.
    """
    metric, absolute, motion = True, True, "G1"
    pos = {"X": None, "Y": None, "Z": None}
    feed, power, spindle = None, 0.0, "M5"
    warnings: list[str] = []
    for line in done_lines:
        if line.startswith("$"):
            continue
        # Words after a comment/whitespace-stripped line look like G1X10.5Y3S500
        for letter, val in _WORD.findall(line):
            v = float(val)
            if letter == "G":
                g = round(v * 10) / 10
                if g == 20: metric = False
                elif g == 21: metric = True
                elif g == 90: absolute = True
                elif g == 91: absolute = False
                elif g in (0, 1): motion = f"G{int(g)}"
                elif g in (2, 3): motion = "G1"
            elif letter == "M":
                if v in (3, 4, 5): spindle = f"M{int(v)}"
            elif letter == "S":
                power = v
            elif letter == "F":
                feed = v
            elif letter in pos:
                cur = pos[letter]
                if absolute:
                    pos[letter] = v
                else:
                    pos[letter] = (cur or 0.0) + v
    cmds = ["G21" if metric else "G20", "G90", "M5"]
    move = "".join(f"{k}{pos[k]:g}" for k in "XY" if pos[k] is not None)
    if pos["Z"] is not None:
        move += f"Z{pos['Z']:g}"
    if move:
        cmds.append("G0" + move)
    else:
        warnings.append("no absolute position found before the resume point")
    if feed is not None:
        cmds.append(f"G1F{feed:g}")  # sets feed and leaves G1 modal
    if spindle == "M4":
        cmds.append(f"M4S{power:g}")
    elif spindle == "M3":
        cmds.append("M3S0")
        warnings.append("program uses M3 (constant power): laser power is 0 until the next S word")
    if motion == "G0":
        cmds.append("G0")
    return cmds, warnings
