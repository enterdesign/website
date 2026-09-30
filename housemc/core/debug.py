"""Debug trace: every command, raw device traffic and event, kept in a ring buffer,
streamed live to the GUI and written to a rotating file (data_dir/debug.log)."""
from __future__ import annotations

import asyncio
import logging
import logging.handlers
import time
from collections import deque
from pathlib import Path
from typing import Callable

MAX_TEXT = 400

# kinds: cmd (GUI/API command), event, error, tx/rx (raw device traffic),
#        stream (job lines + their acks; high volume), poll (status polling; very noisy)


class DebugLog:
    def __init__(self, loop: asyncio.AbstractEventLoop, path: Path, broadcast: Callable[[dict], None],
                 maxlen: int = 3000):
        self.loop, self.broadcast = loop, broadcast
        self.ring: deque[dict] = deque(maxlen=maxlen)
        self._pending: list[dict] = []
        self._flush_scheduled = False
        self._file = logging.getLogger(f"housemc.debugfile.{id(self)}")
        self._file.propagate = False
        self._file.setLevel(logging.INFO)
        h = logging.handlers.RotatingFileHandler(path, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s.%(msecs)03d %(message)s", "%Y-%m-%d %H:%M:%S"))
        self._file.addHandler(h)
        self._handler = h

    def add(self, device: str, kind: str, text: str) -> None:
        """Thread-safe."""
        e = {"t": time.time(), "dev": device, "kind": kind,
             "text": text if len(text) <= MAX_TEXT else text[:MAX_TEXT] + "…"}
        self.loop.call_soon_threadsafe(self._add_local, e)

    def _add_local(self, e: dict) -> None:
        self.ring.append(e)
        self._file.info("[%s] %-6s %s", e["dev"], e["kind"], e["text"])
        self._pending.append(e)
        if not self._flush_scheduled:  # batch GUI updates (streaming can be hundreds of lines/s)
            self._flush_scheduled = True
            self.loop.call_later(0.25, self._flush)

    def _flush(self) -> None:
        self._flush_scheduled = False
        batch, self._pending = self._pending[-500:], []
        if batch:
            self.broadcast({"type": "debug", "entries": batch})

    def entries(self, limit: int = 1000) -> list[dict]:
        return list(self.ring)[-limit:]

    def as_text(self) -> str:
        return "\n".join(
            f"{time.strftime('%H:%M:%S', time.localtime(e['t']))}.{int(e['t'] % 1 * 1000):03d} "
            f"[{e['dev']}] {e['kind']:6} {e['text']}" for e in self.ring)

    def close(self) -> None:
        self._file.removeHandler(self._handler)
        self._handler.close()
