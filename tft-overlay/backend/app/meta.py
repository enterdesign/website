from __future__ import annotations

import json
import logging
from pathlib import Path

from .models import Comp

log = logging.getLogger("meta")


def load_comps(data_dir: Path) -> list[Comp]:
    """data/comps.json (from the meta pipeline) or data/comps.sample.json."""
    for name in ("comps.json", "comps.sample.json"):
        p = data_dir / name
        if p.exists():
            raw = json.loads(p.read_text(encoding="utf-8"))
            comps = [Comp.model_validate(c) for c in raw["comps"]]
            log.info("loaded %d comps from %s", len(comps), name)
            return comps
    raise FileNotFoundError("neither data/comps.json nor data/comps.sample.json exists")
