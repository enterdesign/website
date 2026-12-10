"""Match simulator: sends GEP-shaped events to /ingest (DA_* names, JSON as strings).

The scenario is generated from the loaded comps: the player starts with items and units for
comp B, then the board gradually turns into comp A, so the app should suggest switching.
Usage (from backend/):  python tools/simulate.py [--speed 1.0] [--url ws://127.0.0.1:8765/ingest]
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

import websockets

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import DATA_DIR  # noqa: E402
from app.meta import load_comps  # noqa: E402
from app.staticdata import load_static  # noqa: E402

ME = "Player"


def info(key, value):
    return {"kind": "info", "payload": {"feature": "sim", "category": "sim", "key": key,
                                        "value": value if isinstance(value, str) else json.dumps(value)}}


def U(uid, star=1):
    return {"name": f"DA_{uid}17", "level": str(star), "item_1": "", "item_2": "", "item_3": ""}


def cells(units):
    return {f"cell_{i}": u for i, u in enumerate(units)}


def shop(*ids):
    return {f"slot_{i}": {"name": f"DA_{n}17" if n else ""} for i, n in enumerate(ids, 1)}


def loose(static, items):
    parts: dict[str, int] = {}
    for it in items:
        for c in static.item(it).components:
            parts[c] = parts.get(c, 0) + 1
    return [{"summoner": ME, "tag_line": "EUW", "bench_items": [
        {"name": f"DA_Component_{k}", "count": v} for k, v in parts.items()]}]


def step(stage, gold, level, xp, hp, shop_, board, bench, items, outcome=None):
    msgs = [info("round_type", {"stage": stage, "name": "Combat", "type": "PVP"}),
            info("gold", str(gold)), info("health", str(hp)),
            info("xp", {"level": level, "current_xp": xp, "xp_max": 20}),
            info("shop_pieces", shop(*shop_)), info("board_pieces", cells(board)),
            info("bench_pieces", cells(bench)), info("item_bench", items)]
    if outcome:
        msgs.append(info("round_outcome", {ME: {"outcome": outcome}}))
    return msgs


def build_script():
    static = load_static(DATA_DIR, offline=True)
    comps = load_comps(DATA_DIR)
    a, b = comps[0], comps[1]
    ids = lambda c, *roles: [u.id for u in c.units if u.role in roles]  # noqa: E731
    bis = lambda c: [i for u in c.units for i in u.items]  # noqa: E731
    ac, bc = ids(a, "core", "flex"), ids(b, "core", "flex")
    a_carry, b_carry = ids(a, "carry")[0], ids(b, "carry")[0]
    return [
        step("2-1", 8, 3, 2, 100, [bc[0], ac[0], bc[1], ac[1], None],
             [U(bc[0])], [], loose(static, bis(b)[:3])),
        step("2-5", 24, 4, 6, 92, [bc[1], ac[0], bc[2], ac[2], b_carry],
             [U(bc[0]), U(bc[1])], [U(ac[0])], loose(static, bis(b)[:2] + bis(a)[:1]), "victory"),
        step("3-2", 32, 6, 10, 84, [ac[0], ac[1], bc[0], ac[2], a_carry],
             [U(bc[0]), U(ac[0], 2), U(ac[1]), U(ac[2])], [U(a_carry)], loose(static, bis(a)[:3]), "victory"),
        step("4-1", 41, 7, 4, 76, [ac[3], a_carry, ac[0], bc[1], None],
             [U(ac[0], 2), U(ac[1]), U(ac[2]), U(a_carry, 2), U(ac[3])], [U(bc[0])],
             loose(static, bis(a)[1:3]), "defeat"),
    ]


async def main(url, speed):
    script = build_script()
    async with websockets.connect(url) as ws:
        send = lambda m: ws.send(json.dumps(m))  # noqa: E731
        await send({"kind": "event", "payload": {"name": "match_start", "data": ""}})
        await send(info("summoner_name", ME))
        await send(info("match_state", {"in_progress": True}))
        for msgs in script:
            for m in msgs:
                await send(m)
            print("->", json.loads(msgs[0]["payload"]["value"])["stage"])
            await asyncio.sleep(4 / speed)
        await asyncio.sleep(1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="ws://127.0.0.1:8765/ingest")
    ap.add_argument("--speed", type=float, default=1.0)
    a = ap.parse_args()
    asyncio.run(main(a.url, a.speed))
