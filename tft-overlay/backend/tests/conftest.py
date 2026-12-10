import os

os.environ["TFT_OFFLINE"] = "1"  # testy nie ruszają sieci

import pytest

from app.config import DATA_DIR
from app.engine.session import Session
from app.meta import load_comps
from app.staticdata import demo


@pytest.fixture()
def sess():
    return Session(demo(), load_comps(DATA_DIR))


def info(key, value):
    return {"kind": "info", "payload": {"feature": "x", "category": "x", "key": key, "value": value}}


def unit(name, star=1, *items):
    d = {"name": name, "level": str(star), "item_1": "", "item_2": "", "item_3": ""}
    for i, it in enumerate(items, 1):
        d[f"item_{i}"] = it
    return d
