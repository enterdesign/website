from __future__ import annotations

from housemc.core.device import CommandError, Device, register


@register("switch")
class Switch(Device):
    """On/off output (relay for shed lights, extraction fan, air assist ...).

    config: pin (BCM number), backend: sim | gpiozero, active_high (default true)
    """

    async def start(self) -> None:
        self._out = None
        if self.config.get("backend", "sim") == "gpiozero":
            from gpiozero import OutputDevice  # only exists/needed on the Pi
            self._out = OutputDevice(self.config["pin"], active_high=self.config.get("active_high", True),
                                     initial_value=False)
        self.set_state(on=False, pin=self.config.get("pin"), backend=self.config.get("backend", "sim"))

    async def stop(self) -> None:
        if self._out:
            self._out.off()
            self._out.close()

    async def command(self, action: str, params: dict):
        if action not in ("on", "off", "toggle"):
            raise CommandError(f"unknown action '{action}'")
        on = (not self.state["on"]) if action == "toggle" else action == "on"
        if self._out:
            self._out.on() if on else self._out.off()
        self.set_state(on=on)
