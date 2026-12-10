"""Dane statyczne: postacie (koszt, ikony) i itemy (receptury).

Source: Community Dragon (cdragon/tft/en_us.json), cached in compact form. If it is
unreachable, the bundled snapshot data/static_snapshot.json is used (real, but may be stale).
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
MIN_SET_UNITS = 20


@dataclass
class UnitInfo:
    name: str
    cost: int | None = None
    traits: list[str] = field(default_factory=list)
    icon: str | None = None


@dataclass
class ItemInfo:
    name: str
    components: list[str] = field(default_factory=list)  # empty = base component / not craftable
    icon: str | None = None


@dataclass
class Static:
    source: str  # "cdragon" | "snapshot" | "demo" (tests)
    units: dict[str, UnitInfo]
    items: dict[str, ItemInfo]
    set_number: int | None = None

    def __post_init__(self) -> None:
        self._components = {c for i in self.items.values() for c in i.components}

    def unit(self, uid: str) -> UnitInfo:
        return self.units.get(uid) or UnitInfo(name=uid.capitalize())

    def item(self, iid: str) -> ItemInfo:
        return self.items.get(iid) or ItemInfo(name=iid)

    def is_component(self, iid: str) -> bool:
        return iid in self._components

    def units_of_cost(self, cost: int) -> int:
        return sum(1 for u in self.units.values() if u.cost == cost)


def _icon(path: str | None) -> str | None:
    if not path:
        return None
    return CDRAGON_ASSETS + path.lower().rsplit(".", 1)[0] + ".png"


def from_cdragon(raw: dict) -> Static:
    """Parse Community Dragon `cdragon/tft/en_us.json` (structure verified against live data).

    `sets` is keyed by set number. Every set also lists monsters, dummies and summons, so a
    unit counts as shoppable only if it carries the `TFT{n}_` prefix, costs 1-5 and has traits.
    Upcoming sets can exist as empty placeholders, hence "highest set with enough units".
    """
    best: tuple[int, dict[str, UnitInfo]] | None = None
    for key, data in (raw.get("sets") or {}).items():
        if not str(key).isdigit():
            continue
        units = {}
        for c in data.get("champions", []):
            api = c.get("apiName", "")
            if api.startswith(f"TFT{key}_") and "TraitClone" not in api and c.get("cost") in (1, 2, 3, 4, 5) and c.get("traits"):
                units[canon(api)] = UnitInfo(
                    name=c.get("name") or api, cost=int(c["cost"]), traits=list(c["traits"]),
                    icon=_icon(c.get("tileIcon") or c.get("squareIcon")),
                )
        if len(units) >= MIN_SET_UNITS and (best is None or int(key) > best[0]):
            best = (int(key), units)

    items = {}
    for it in raw.get("items", []):
        api = it.get("apiName", "")
        if not api.startswith("TFT_Item_"):  # standard items; set-specific gimmicks are ignored
            continue
        items[canon(api)] = ItemInfo(
            name=it.get("name") or api,
            components=[canon(c) for c in it.get("composition") or []],
            icon=_icon(it.get("icon")),
        )
    return Static("cdragon", best[1] if best else {}, items, set_number=best[0] if best else None)


def to_compact(st: Static) -> dict:
    return {
        "set_number": st.set_number,
        "units": {k: vars(v) for k, v in st.units.items()},
        "items": {k: vars(v) for k, v in st.items.items()},
    }


def from_compact(d: dict, source: str) -> Static:
    return Static(source, {k: UnitInfo(**v) for k, v in d["units"].items()},
                  {k: ItemInfo(**v) for k, v in d["items"].items()}, set_number=d.get("set_number"))


def snapshot() -> Static:
    """Offline fallback: a stored real snapshot of Community Dragon data (may be stale)."""
    path = Path(__file__).resolve().parent.parent / "data" / "static_snapshot.json"
    return from_compact(json.loads(path.read_text(encoding="utf-8")), "snapshot")


def load_static(data_dir: Path, offline: bool = False) -> Static:
    cache = data_dir / "cache" / "static.json"
    stale = not cache.exists() or time.time() - cache.stat().st_mtime > CACHE_MAX_AGE
    if stale and not offline:
        try:
            req = urllib.request.Request(CDRAGON_URL, headers={"User-Agent": "tft-overlay/0.1"})
            with urllib.request.urlopen(req, timeout=60) as r:
                st = from_cdragon(json.loads(r.read()))
            if st.units:
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps(to_compact(st)), encoding="utf-8")
                log.info("fetched Community Dragon data: set %s, %d units", st.set_number, len(st.units))
        except Exception as e:  # network blocked, bad JSON, ...
            log.warning("Community Dragon unavailable: %s", e)
    if cache.exists():
        try:
            return from_compact(json.loads(cache.read_text(encoding="utf-8")), "cdragon")
        except Exception as e:
            log.warning("static cache is corrupt: %s", e)
    log.warning("using the bundled offline snapshot (may be stale)")
    return snapshot()
