"""Base class and registry for everything HouseMC can control.

To add a new thing (a relay, a sensor, another machine) write a subclass,
decorate it with ``@register("kind")`` and list it in the config file.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


class CommandError(Exception):
    """Raised by a device when a command is invalid or refused."""


@dataclass
class Context:
    loop: asyncio.AbstractEventLoop
    data_dir: Path
    publish: Callable[[str, dict], None]
    debug: Callable[[str, str, str], None] | None = None   # (device, kind, text)


REGISTRY: dict[str, type["Device"]] = {}


def register(kind: str):
    def deco(cls):
        cls.kind = kind
        REGISTRY[kind] = cls
        return cls
    return deco


class Device:
    kind = "device"

    def __init__(self, name: str, config: dict, ctx: Context):
        self.name = name
        self.config = config
        self.ctx = ctx
        self.label = config.get("label", name)
        self.state: dict[str, Any] = {}

    @staticmethod
    def is_busy(state: dict) -> bool:
        """True while the device is doing a job (used by safety rules)."""
        return False

    async def start(self) -> None: ...

    async def stop(self) -> None: ...

    async def command(self, action: str, params: dict) -> Any:
        raise CommandError(f"{self.kind} has no action '{action}'")

    async def upload(self, filename: str, data: bytes) -> Any:
        raise CommandError(f"{self.kind} does not accept uploads")

    def log(self, kind: str, text: str) -> None:
        """Write to the debug trace (thread-safe)."""
        if self.ctx.debug:
            self.ctx.debug(self.name, kind, text)

    def set_state(self, **fields) -> None:
        """Merge fields into state and push to the GUI if anything changed.
        Safe to call from any thread."""
        if all(self.state.get(k) == v for k, v in fields.items()):
            return
        self.state.update(fields)
        self.ctx.loop.call_soon_threadsafe(self.ctx.publish, self.name, dict(self.state))
