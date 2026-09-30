import argparse
import logging

import uvicorn

from housemc.app import create_app

p = argparse.ArgumentParser(prog="housemc")
p.add_argument("--config", default="config.sim.yaml")
p.add_argument("--host", default="0.0.0.0")
p.add_argument("--port", type=int, default=8080)
a = p.parse_args()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
uvicorn.run(create_app(a.config), host=a.host, port=a.port, log_level="info")
