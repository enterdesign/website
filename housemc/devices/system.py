from __future__ import annotations

import asyncio
import os
import shutil
import socket

from housemc.core.device import Device, register


def _cpu_temp() -> float | None:
    try:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            return round(int(f.read()) / 1000, 1)
    except (OSError, ValueError):
        return None


def _uptime() -> int | None:
    try:
        with open("/proc/uptime") as f:
            return int(float(f.read().split()[0]))
    except (OSError, ValueError):
        return None


@register("system")
class SystemInfo(Device):
    """Health of the Pi itself: temperature, load, disk, uptime."""

    async def start(self) -> None:
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self._task.cancel()

    async def _loop(self) -> None:
        while True:
            du = shutil.disk_usage(self.ctx.data_dir)
            self.set_state(hostname=socket.gethostname(), cpu_temp=_cpu_temp(),
                           load=round(os.getloadavg()[0], 2), uptime=_uptime(),
                           disk_free_gb=round(du.free / 1e9, 1), cpus=os.cpu_count())
            await asyncio.sleep(5)
