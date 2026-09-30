from __future__ import annotations

import asyncio

from housemc.core.device import CommandError, Device, register
from .grbl_jobs import GcodeError, JobStore
from .grbl_link import GrblController

_ACTIONS = {
    "send_line", "jog", "home", "unlock", "laser_off", "set_origin", "goto", "laser_test",
    "reset", "feed_hold", "cycle_start",
    "job_start", "job_pause", "job_resume", "job_stop", "job_delete",
}


@register("grbl")
class GrblLaser(Device):
    """GRBL laser engraver (Sculpfun S9 etc.) on a serial port.

    config: port (default /dev/ttyUSB0 or a pyserial URL), baud, test_power_max, s_max
    """

    @staticmethod
    def is_busy(state: dict) -> bool:
        return (state.get("job") or {}).get("state") in ("running", "paused")

    async def start(self) -> None:
        store = JobStore(self.ctx.data_dir / "jobs" / self.name)
        self.ctl = GrblController(
            port=self.config.get("port", "/dev/ttyUSB0"), store=store,
            on_state=lambda s: self.set_state(**s), baud=self.config.get("baud", 115200),
            test_power_max=self.config.get("test_power_max", 30.0),
            s_max=self.config.get("s_max", 1000.0), debug=self.log)
        self.ctl.start()

    async def stop(self) -> None:
        await asyncio.to_thread(self.ctl.stop)

    async def command(self, action: str, params: dict):
        if action not in _ACTIONS:
            raise CommandError(f"unknown action '{action}'")
        try:
            fut = self.ctl.submit(lambda: getattr(self.ctl, f"cmd_{action}")(**params))
            return await asyncio.wait_for(asyncio.wrap_future(fut), 5)
        except TypeError as e:
            raise CommandError(f"bad parameters: {e}")

    async def upload(self, filename: str, data: bytes):
        try:
            text = data.decode("utf-8", "replace")
            fut = self.ctl.submit(self.ctl.add_job, filename, text)
            return (await asyncio.wrap_future(fut)).to_dict()
        except GcodeError as e:
            raise CommandError(str(e))
