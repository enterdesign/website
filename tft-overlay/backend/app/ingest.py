"""Zdarzenia Overwolf GEP -> GameState.

Aplikacja Overwolf przesyła surowe obiekty bez przetwarzania:
  {"kind":"info","payload":{...}}   onInfoUpdates2 (forma płaska lub zagnieżdżona)
  {"kind":"event","payload":{"name":..,"data":..}}
  {"kind":"snapshot","payload":{...}} wynik getInfo po starcie
Reducer rozpoznaje dane po KLUCZU (gold, shop_pieces, ...), bo klucze są unikalne.
"""
from __future__ import annotations

import json
from typing import Any, Iterator

from .models import GameState, Unit
from .normalize import canon


def _j(v: Any) -> Any:
    if isinstance(v, str) and v.strip()[:1] in ("{", "["):
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def _int(v: Any, default: int = 0) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return default


def flatten(msg: dict) -> Iterator[tuple[str, Any]]:
    kind, p = msg.get("kind"), msg.get("payload") or {}
    if kind == "info":
        if "key" in p:
            yield p["key"], p.get("value", p.get("data"))
        elif isinstance(p.get("info"), dict):
            for kv in p["info"].values():
                if isinstance(kv, dict):
                    yield from kv.items()
    elif kind == "snapshot":
        for kv in p.values():
            if isinstance(kv, dict):
                yield from kv.items()
    elif kind == "event":
        yield "event:" + str(p.get("name")), p.get("data")


def _units(raw: Any) -> list[Unit]:
    d = _j(raw)
    out: list[Unit] = []
    if not isinstance(d, dict):
        return out
    for cell, u in d.items():
        uid = canon(u.get("name"))
        if not uid:
            continue
        items = [canon(u[k]) for k in ("item_1", "item_2", "item_3") if u.get(k)]
        out.append(Unit(uid, max(_int(u.get("level"), 1), 1), items, cell))
    return out


def _shop(raw: Any) -> list[str | None]:
    d = _j(raw)
    if not isinstance(d, dict):
        return []
    slots = sorted(d.items(), key=lambda kv: _int(kv[0].split("_")[-1]))
    out: list[str | None] = []
    for _, u in slots:
        name = (u or {}).get("name", "")
        out.append(None if not name or "sold" in name.lower() else canon(name))
    return out


def apply(state: GameState, msg: dict) -> bool:
    changed = False
    for key, val in flatten(msg):
        val = _j(val)
        before = repr(state)
        _apply_one(state, key, val)
        changed = changed or repr(state) != before
    return changed


def _apply_one(s: GameState, key: str, v: Any) -> None:
    if key == "event:match_start":
        me = s.me
        s.__dict__.update(GameState(match_epoch=s.match_epoch + 1, in_match=True, me=me).__dict__)
    elif key == "event:match_end":
        s.in_match = False
    elif key == "match_state" and isinstance(v, dict):
        s.in_match = bool(v.get("in_progress"))
    elif key == "summoner_name":
        s.me = str(v)
    elif key == "gold":
        s.gold = _int(v)
    elif key == "health":
        s.hp = _int(v)
    elif key == "rank":
        s.rank = _int(v)
    elif key == "xp" and isinstance(v, dict):
        s.level, s.xp, s.xp_max = _int(v.get("level"), 1), _int(v.get("current_xp")), _int(v.get("xp_max"))
    elif key == "round_type" and isinstance(v, dict):
        s.stage, s.round_type = str(v.get("stage", s.stage)), str(v.get("type", ""))
    elif key == "round_outcome" and isinstance(v, dict) and s.me in v:
        won = (v[s.me] or {}).get("outcome") == "victory"
        s.streak = (s.streak + 1 if s.streak > 0 else 1) if won else (s.streak - 1 if s.streak < 0 else -1)
    elif key == "shop_pieces":
        s.shop = _shop(v)
    elif key == "board_pieces":
        s.board = _units(v)
    elif key == "bench_pieces":
        s.bench = _units(v)
    elif key == "item_bench" and isinstance(v, list):
        for entry in v:
            if entry.get("summoner") == s.me:
                s.item_bench = {canon(i["name"]): int(i.get("count", 1)) for i in entry.get("bench_items", [])}
    elif key == "player_status" and isinstance(v, dict) and not s.me:
        s.me = next((n for n, p in v.items() if p.get("localplayer")), "")
