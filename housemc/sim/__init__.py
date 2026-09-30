"""Hardware simulators so HouseMC can be developed and tested on any PC."""


class SimServer:
    def __init__(self, server, on_close=None):
        self.server, self.on_close = server, on_close

    async def aclose(self) -> None:
        if self.on_close:
            await self.on_close()
        self.server.close()
        await self.server.wait_closed()
