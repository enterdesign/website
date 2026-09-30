"""Synchronous GRBL 1.1 controller: serial link + character-counting G-code streamer.

Runs in its own thread. All serial writes happen in that thread; other threads
talk to it through ``submit()``. The port may be a device (/dev/ttyUSB0) or any
pyserial URL such as ``socket://127.0.0.1:8023`` (used by the simulator).
"""
from __future__ import annotations

import concurrent.futures
import logging
import queue
import re
import threading
import time
from collections import deque
from typing import Callable

import serial

from housemc.core.device import CommandError
from .grbl_jobs import ACTIVE, RESUMABLE, Job, JobStore, resume_prelude

log = logging.getLogger("housemc.grbl")

RX_BUFFER = 127  # GRBL serial RX buffer; we never have more unacknowledged bytes than this
_STATUS = re.compile(r"<([^|>]+)((?:\|[^|>]+)*)>")


class GrblController:
    def __init__(self, port: str, store: JobStore, on_state: Callable[[dict], None],
                 baud: int = 115200, poll: float = 0.2, reconnect: float = 2.0,
                 test_power_max: float = 30.0, s_max: float = 1000.0, debug=None):
        self.port, self.baud, self.store = port, baud, store
        self.on_state = on_state
        self._debug = debug
        self.poll_interval, self.reconnect = poll, reconnect
        self.test_power_max, self.s_max = test_power_max, s_max

        self._cmds: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.ser: serial.SerialBase | None = None
        self._buf = b""

        self.connected = False
        self.machine = {"state": "Disconnected", "mpos": None, "wpos": None,
                        "wco": [0.0, 0.0, 0.0], "feed": 0, "spindle": 0}
        self.message = ""

        self.job: Job | None = None
        self._send_q: deque[tuple[str, int | None]] = deque()
        self._pending: deque[tuple[int, int | None]] = deque()
        self._pending_bytes = 0
        self._stop_at: float | None = None
        self._last_poll = self._last_save = self._last_emit = 0.0
        self._status_at = 0.0
        self._jobs_dirty = True
        self._jobs_cache: list[dict] = []

        for j in self.store.recover():
            log.warning("job %s was interrupted by a restart; resumable from line %d", j.id, j.acked)

    def _dbg(self, kind: str, text: str) -> None:
        if self._debug:
            self._debug(kind, text)

    # ---------------------------------------------------------------- thread plumbing
    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="grbl", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)
        if self.job and self.job.state in ACTIVE:
            self._finish_job("interrupted", "HouseMC shut down during job")
        self._close()

    def submit(self, fn, *args) -> concurrent.futures.Future:
        """Run fn(*args) inside the controller thread; returns a Future."""
        fut: concurrent.futures.Future = concurrent.futures.Future()
        self._cmds.put((fut, fn, args))
        return fut

    def _run(self) -> None:
        while not self._stop.is_set():
            if self.ser is None and not self._open():
                self._stop.wait(self.reconnect)
                continue
            try:
                self._drain_cmds()
                self._read()
                self._stream()
                self._housekeeping()
            except (serial.SerialException, OSError) as e:
                self._disconnected(str(e))
            except Exception:  # never let the thread die silently
                log.exception("controller loop error")
                time.sleep(0.2)

    def _drain_cmds(self) -> None:
        while True:
            try:
                fut, fn, args = self._cmds.get_nowait()
            except queue.Empty:
                return
            try:
                fut.set_result(fn(*args))
            except Exception as e:
                fut.set_exception(e)

    # ---------------------------------------------------------------- link
    def _open(self) -> bool:
        try:
            self.ser = serial.serial_for_url(self.port, baudrate=self.baud, timeout=0.02,
                                             write_timeout=2)
        except (serial.SerialException, OSError) as e:
            self.machine["state"] = "Disconnected"
            self.message = f"cannot open {self.port}: {e}"
            self._emit(force=True)
            return False
        self.connected = True
        self._dbg("event", f"opened {self.port}")
        self._buf = b""
        self.machine["state"] = "Connecting"
        self.message = "connected"
        self._write_raw(b"?")
        self._emit(force=True)
        return True

    def _close(self) -> None:
        if self.ser:
            try:
                self.ser.close()
            except Exception:
                pass
        self.ser = None

    def _disconnected(self, why: str) -> None:
        log.warning("GRBL link lost: %s", why)
        self._dbg("event", f"link lost: {why}")
        self._close()
        self.connected = False
        self.machine.update(state="Disconnected")
        self._pending.clear()
        self._pending_bytes = 0
        self._send_q.clear()
        self._stop_at = None
        if self.job and self.job.state in ACTIVE:
            self._finish_job("interrupted", f"link lost: {why}")
        self.message = f"link lost: {why}"
        self._emit(force=True)

    _RT = {b"?": ("poll", "? (status)"), b"!": ("tx", "! (feed hold)"), b"~": ("tx", "~ (cycle start)"),
           b"\x18": ("tx", "Ctrl-X (soft reset)")}

    def _write_raw(self, data: bytes, kind: str | None = None) -> None:
        assert self.ser is not None
        self.ser.write(data)
        k, text = self._RT.get(data) or (kind or "tx", data.decode("ascii", "replace").strip())
        self._dbg(k, text)

    def _read(self) -> None:
        assert self.ser is not None
        data = self.ser.read(512)
        if not data:
            return
        self._buf += data
        while b"\n" in self._buf:
            raw, self._buf = self._buf.split(b"\n", 1)
            line = raw.decode("ascii", "replace").strip()
            if line:
                self._on_line(line)

    # ---------------------------------------------------------------- incoming
    def _on_line(self, line: str) -> None:
        if line.startswith("<"):
            self._dbg("poll", line)
        elif line != "ok" and not line.startswith("error:"):   # ok/error are logged in _acked
            self._dbg("rx", line)
        if line == "ok":
            self._acked(None)
        elif line.startswith("error:"):
            self._acked(line)
        elif line.startswith("<"):
            self._on_status(line)
        elif line.startswith("ALARM:"):
            self.machine["state"] = "Alarm"
            self.message = line
            self._pending.clear()
            self._pending_bytes = 0
            self._send_q.clear()
            if self.job and self.job.state in ACTIVE:
                self._finish_job("interrupted", f"{line} (unlock, check the machine, then resume)")
        elif line.lower().startswith("grbl "):  # banner => controller was reset
            self._pending.clear()
            self._pending_bytes = 0
            self._send_q.clear()
            self.message = line
            if self.job and self.job.state in ACTIVE and self._stop_at is None:
                self._finish_job("interrupted", "GRBL was reset during the job")
        else:
            self.message = line
        self._emit()

    def _acked(self, error: str | None) -> None:
        if not self._pending:
            return
        n, idx = self._pending.popleft()
        self._pending_bytes -= n
        self._dbg("stream" if idx is not None and not error else "rx" if not error else "error",
                  error or "ok" + (f"  (line {idx + 1})" if idx is not None else ""))
        if idx is None:
            if error:
                self.message = error
            return
        job = self.job
        if not job:
            return
        if error:
            self._send_q.clear()
            self._finish_job("error", f"{error} on program line {idx + 1}: "
                                      f"{self.store.lines(job.id)[idx]}")
            return
        job.acked = idx + 1

    def _on_status(self, line: str) -> None:
        m = _STATUS.match(line)
        if not m:
            return
        self.machine["state"] = m.group(1).split(":")[0]
        self._status_at = time.monotonic()
        fields = {}
        for part in m.group(2).split("|")[1:]:
            k, _, v = part.partition(":")
            fields[k] = v
        def vec(s): return [float(x) for x in s.split(",")]
        try:
            if "WCO" in fields:
                self.machine["wco"] = vec(fields["WCO"])
            wco = self.machine["wco"]
            if "MPos" in fields:
                mp = vec(fields["MPos"])
                self.machine["mpos"] = mp
                self.machine["wpos"] = [a - b for a, b in zip(mp, wco)]
            elif "WPos" in fields:
                wp = vec(fields["WPos"])
                self.machine["wpos"] = wp
                self.machine["mpos"] = [a + b for a, b in zip(wp, wco)]
            if "FS" in fields:
                f, s = fields["FS"].split(",")[:2]
                self.machine["feed"], self.machine["spindle"] = float(f), float(s)
        except ValueError:
            pass

    # ---------------------------------------------------------------- streaming
    def _stream(self) -> None:
        job = self.job
        if not job or job.state != "running" or self._stop_at is not None:
            return
        while self._send_q:
            text, idx = self._send_q[0]
            n = len(text) + 1
            if self._pending_bytes + n > RX_BUFFER:
                break
            self._write_raw((text + "\n").encode("ascii"), "stream" if idx is not None else "tx")
            self._pending.append((n, idx))
            self._pending_bytes += n
            self._send_q.popleft()

    def _housekeeping(self) -> None:
        now = time.monotonic()
        if self._stop_at is not None and now >= self._stop_at:  # second half of job stop
            self._write_raw(b"\x18")
            self._stop_at = None
            self._pending.clear()
            self._pending_bytes = 0
        if now - self._last_poll >= self.poll_interval:
            self._write_raw(b"?")
            self._last_poll = now
        job = self.job
        if (job and job.state == "running" and not self._send_q and not self._pending
                and self.machine["state"] == "Idle" and now - self._status_at < 1.0):
            job.acked = job.total
            self._finish_job("done")
        if job and job.state in ACTIVE and now - self._last_save > 0.5:
            self.store.save(job)
            self._last_save = now
        self._emit()

    def _finish_job(self, state: str, error: str | None = None) -> None:
        job = self.job
        if not job:
            return
        job.state, job.error = state, error
        self._dbg("event", f"job '{job.name}' -> {state}, {job.acked}/{job.total} lines" + (f" ({error})" if error else ""))
        if state in ("done", "error", "interrupted", "cancelled"):
            job.finished = time.time()
        self.store.save(job)
        self._jobs_dirty = True
        self._emit(force=True)

    # ---------------------------------------------------------------- state out
    def _emit(self, force: bool = False) -> None:
        now = time.monotonic()
        if not force and now - self._last_emit < 0.2:
            return
        self._last_emit = now
        if self._jobs_dirty or (self.job and self.job.state in ACTIVE):
            self._jobs_cache = [j.to_dict() for j in self.store.list(15)]
            if self.job and self.job.state in ACTIVE:  # live counters, not the throttled file
                for d in self._jobs_cache:
                    if d["id"] == self.job.id:
                        d.update(self.job.to_dict())
            self._jobs_dirty = False
        self.on_state({
            "connected": self.connected, "port": self.port, "machine": dict(self.machine),
            "message": self.message,
            "job": self.job.to_dict() if self.job else None, "jobs": self._jobs_cache,
        })

    # ---------------------------------------------------------------- commands (run in thread)
    def _need_link(self) -> None:
        if not self.connected:
            raise CommandError("laser is not connected")

    def _job_active(self) -> bool:
        return bool(self.job and self.job.state in ACTIVE)

    def _manual(self, line: str) -> None:
        self._need_link()
        if self._job_active():
            raise CommandError("a job is active; pause or stop it first")
        n = len(line) + 1
        if self._pending_bytes + n > RX_BUFFER:
            raise CommandError("controller busy, try again")
        self._write_raw((line + "\n").encode("ascii"))
        self._pending.append((n, None))
        self._pending_bytes += n

    def cmd_send_line(self, line: str) -> None:
        self._manual(line.strip().upper())

    def cmd_jog(self, x: float = 0, y: float = 0, z: float = 0, feed: float = 3000) -> None:
        axes = "".join(f"{a}{v:g}" for a, v in (("X", x), ("Y", y), ("Z", z)) if v)
        if not axes:
            return
        self._manual(f"$J=G91G21{axes}F{feed:g}")

    def cmd_home(self) -> None: self._manual("$H")
    def cmd_unlock(self) -> None: self._manual("$X")
    def cmd_laser_off(self) -> None: self._manual("M5")
    def cmd_set_origin(self) -> None: self._manual("G10L20P1X0Y0")

    def cmd_goto(self, x: float, y: float, feed: float = 3000) -> None:
        self._manual(f"G90G21G0X{x:g}Y{y:g}")

    def cmd_laser_test(self, power: float = 1.0) -> None:
        """Low-power point shot for focusing/positioning. Percent of max, capped."""
        p = min(float(power), self.test_power_max)
        self._manual(f"M3S{p / 100 * self.s_max:g}")

    def cmd_reset(self) -> None:
        self._need_link()
        self._write_raw(b"\x18")

    def cmd_feed_hold(self) -> None:
        self._need_link()
        self._write_raw(b"!")

    def cmd_cycle_start(self) -> None:
        self._need_link()
        self._write_raw(b"~")

    # -- jobs
    def cmd_job_start(self, job_id: str, restart: bool = False, rewind: int = 0) -> dict:
        self._need_link()
        if self._job_active():
            raise CommandError("another job is already active")
        if self.machine["state"] not in ("Idle",):
            raise CommandError(f"machine is {self.machine['state']}, must be Idle to start")
        job = self.store.get(job_id)
        if not job:
            raise CommandError("no such job")
        lines = self.store.lines(job_id)
        start, warnings, prelude = 0, [], []
        if job.state in RESUMABLE and not restart:
            start = max(0, job.acked - max(0, int(rewind)))
        if start > 0:
            prelude, warnings = resume_prelude(lines[:start])
        job.state, job.error, job.acked, job.finished = "running", None, start, None
        job.started = job.started or time.time()
        self.job = job
        self._send_q = deque([(c, None) for c in prelude] +
                             [(l, i) for i, l in enumerate(lines) if i >= start])
        self._jobs_dirty = True
        self.store.save(job)
        self.message = f"started {job.name} at line {start + 1}" + (" (resumed)" if start else "")
        self._emit(force=True)
        return {"start_line": start + 1, "prelude": prelude, "warnings": warnings}

    def cmd_job_pause(self) -> None:
        self._need_link()
        if not self.job or self.job.state != "running":
            raise CommandError("no running job")
        self._write_raw(b"!")
        self.job.state = "paused"
        self.store.save(self.job)
        self._emit(force=True)

    def cmd_job_resume(self) -> None:
        self._need_link()
        if not self.job or self.job.state != "paused":
            raise CommandError("no paused job")
        self._write_raw(b"~")
        self.job.state = "running"
        self.store.save(self.job)
        self._emit(force=True)

    def cmd_job_stop(self) -> None:
        if not self._job_active():
            raise CommandError("no active job")
        self._send_q.clear()
        if self.connected:
            self._write_raw(b"!")
            self._stop_at = time.monotonic() + 0.3  # let the machine decelerate, then reset
        self._finish_job("cancelled", "stopped by user")

    def cmd_job_delete(self, job_id: str) -> None:
        if self.job and self.job.id == job_id and self._job_active():
            raise CommandError("job is active")
        self.store.delete(job_id)
        if self.job and self.job.id == job_id:
            self.job = None
        self._jobs_dirty = True
        self._emit(force=True)

    def add_job(self, name: str, text: str) -> Job:
        job = self.store.add(name, text)
        self._jobs_dirty = True
        return job
