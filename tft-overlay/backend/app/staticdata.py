"""Dane statyczne: postacie (koszt, ikony) i itemy (receptury).

Źródło docelowe: Community Dragon (cdragon/tft/en_us.json). Gdy niedostępne,
używany jest cache, a w ostateczności zestaw DEMO (placeholder, nie prawdziwy set).
"""
from __future__ import annotations

import json
import logging
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .normalize import canon

log = logging.getLogger("static")

CDRAGON_URL = "https://raw.communitydragon.org/latest/cdragon/tft/en_us.json"
CDRAGON_ASSETS = "https://raw.communitydragon.org/latest/game/"
CACHE_MAX_AGE = 24 * 3600


@dataclass
class UnitInfo:
    name: str
    cost: int | None = None
    traits: list[str] = field(default_factory=list)
    icon: str | None = None


@dataclass
class ItemInfo:
    name: str
    components: list[str] = field(default_factory=list)  # puste = komponent / nie do złożenia
    icon: str | None = None


@dataclass
class Static:
    source: str  # "cdragon" | "demo"
    units: dict[str, UnitInfo]
    items: dict[str, ItemInfo]

    def unit(self, uid: str) -> UnitInfo:
        return self.units.get(uid) or UnitInfo(name=uid.capitalize())

    def item(self, iid: str) -> ItemInfo:
        return self.items.get(iid) or ItemInfo(name=iid)

    def is_component(self, iid: str) -> bool:
        return any(iid in i.components for i in self.items.values())

    def units_of_cost(self, cost: int) -> int:
        return sum(1 for u in self.units.values() if u.cost == cost)


def _icon(path: str | None) -> str | None:
    if not path:
        return None
    return CDRAGON_ASSETS + path.lower().rsplit(".", 1)[0] + ".png"


def from_cdragon(raw: dict) -> Static:
    """UNVERIFIED: struktura JSON-a odtworzona z pamięci (sets/setData, items[].composition).
    Zweryfikować na żywych danych po odblokowaniu hosta."""
    champs: list[dict] = []
    sets = raw.get("sets")
    if isinstance(sets, dict) and sets:
        key = max(sets, key=lambda k: int(k) if str(k).isdigit() else -1)
        champs = sets[key].get("champions", [])
    elif raw.get("setData"):
        champs = max(raw["setData"], key=lambda s: s.get("number", 0)).get("champions", [])

    units = {}
    for c in champs:
        cost = c.get("cost")
        if not c.get("apiName") or not cost or cost < 1:
            continue
        units[canon(c["apiName"])] = UnitInfo(
            name=c.get("name") or c["apiName"], cost=int(cost),
            traits=list(c.get("traits") or []), icon=_icon(c.get("squareIcon") or c.get("icon")),
        )

    items = {}
    for it in raw.get("items", []):
        if not it.get("apiName"):
            continue
        items[canon(it["apiName"])] = ItemInfo(
            name=it.get("name") or it["apiName"],
            components=[canon(c) for c in it.get("composition") or []],
            icon=_icon(it.get("icon")),
        )
    return Static("cdragon", units, items)


def demo() -> Static:
    path = Path(__file__).resolve().parent.parent / "data" / "demo_static.json"
    d = json.loads(path.read_text(encoding="utf-8"))
    units = {k: UnitInfo(**v) for k, v in d["units"].items()}
    items = {k: ItemInfo(**v) for k, v in d["items"].items()}
    return Static("demo", units, items)


def load_static(data_dir: Path, offline: bool = False) -> Static:
    cache = data_dir / "cache" / "cdragon_tft.json"
    stale = not cache.exists() or time.time() - cache.stat().st_mtime > CACHE_MAX_AGE
    if stale and not offline:
        try:
            with urllib.request.urlopen(CDRAGON_URL, timeout=20) as r:
                body = r.read()
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(body)
            log.info("pobrano dane Community Dragon (%d B)", len(body))
        except Exception as e:  # sieć/host zablokowane
            log.warning("Community Dragon niedostępny: %s", e)
    if cache.exists():
        try:
            st = from_cdragon(json.loads(cache.read_text(encoding="utf-8")))
            if st.units:
                return st
        except Exception as e:
            log.warning("cache Community Dragon uszkodzony: %s", e)
    log.warning("używam danych DEMO")
    return demo()
