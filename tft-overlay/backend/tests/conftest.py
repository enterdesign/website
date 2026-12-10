import json
import os
from pathlib import Path

os.environ["TFT_OFFLINE"] = "1"  # tests never touch the network

import pytest

from app.engine.session import Session
from app.models import Comp
from app.staticdata import from_compact

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture()
def sess():
    static = from_compact(json.loads((FIX / "demo_static.json").read_text()), "demo")
    comps = [Comp.model_validate(c) for c in json.loads((FIX / "demo_comps.json").read_text())["comps"]]
    return Session(static, comps)


def info(key, value):
    return {"kind": "info", "payload": {"feature": "x", "category": "x", "key": key, "value": value}}


def unit(name, star=1, *items):
    d = {"name": name, "level": str(star), "item_1": "", "item_2": "", "item_3": ""}
    for i, it in enumerate(items, 1):
        d[f"item_{i}"] = it
    return d
