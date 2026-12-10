import os
from pathlib import Path

HOST = "127.0.0.1"
PORT = int(os.environ.get("TFT_PORT", "8765"))
DATA_DIR = Path(os.environ.get("TFT_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
OFFLINE = os.environ.get("TFT_OFFLINE", "0") == "1"
