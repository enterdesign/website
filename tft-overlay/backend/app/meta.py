from __future__ import annotations

import json
import logging
from pathlib import Path

from .models import Comp

log = logging.getLogger("meta")


def load_comps(data_dir: Path) -> list[Comp]:
    """data/comps.json (z pipeline'u meta) albo data/comps.demo.json."""
    for name in ("comps.json", "comps.demo.json"):
        p = data_dir / name
        if p.exists():
            raw = json.loads(p.read_text(encoding="utf-8"))
            comps = [Comp.model_validate(c) for c in raw["comps"]]
            log.info("wczytano %d kompów z %s", len(comps), name)
            return comps
    raise FileNotFoundError("brak data/comps.json i data/comps.demo.json")
