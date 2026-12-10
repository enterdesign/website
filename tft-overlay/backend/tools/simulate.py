"""Symulator meczu: wysyła do /ingest zdarzenia w formacie GEP (nazwy DA_*, JSON jako string).

Scenariusz: zaczynasz od itemów pod Encore, a po 3-2 plansza zaczyna układać Arcanist,
więc aplikacja powinna zaproponować zmianę. Użycie:
    python tools/simulate.py [--speed 1.0] [--url ws://127.0.0.1:8765/ingest]
"""
import argparse
import asyncio
import json

import websockets


def info(key, value):
    return {"kind": "info", "payload": {"feature": "sim", "category": "sim", "key": key,
                                        "value": value if isinstance(value, str) else json.dumps(value)}}


def U(name, star=1, *items):
    d = {"name": f"DA_{name}19", "level": str(star), "item_1": "", "item_2": "", "item_3": ""}
    for i, it in enumerate(items, 1):
        d[f"item_{i}"] = it
    return d


def cells(units, prefix="cell"):
    return {f"{prefix}_{i}": u for i, u in enumerate(units)}


def shop(*names):
    return {f"slot_{i}": {"name": f"DA_{n}19" if n else ""} for i, n in enumerate(names, 1)}


def loose(**counts):
    return [{"summoner": "Gracz", "tag_line": "PL", "bench_items": [
        {"name": f"DA_Component_{k}", "count": v} for k, v in counts.items()]}]


def step(stage, gold, level, xp, hp, shop_, board, bench, items, outcome=None):
    msgs = [info("round_type", {"stage": stage, "name": "Combat", "type": "PVP"}),
            info("gold", str(gold)), info("health", str(hp)),
            info("xp", {"level": level, "current_xp": xp, "xp_max": 20}),
            info("shop_pieces", shop(*shop_)), info("board_pieces", cells(board)),
            info("bench_pieces", cells(bench)), info("item_bench", items)]
    if outcome:
        msgs.append(info("round_outcome", {"Gracz": {"outcome": outcome}}))
    return msgs


SCRIPT = [
    step("2-1", 8, 3, 2, 100, ["Lucian", "Annie", "Varus", "Gragas", "Ekko"],
         [U("Lucian")], [], loose(BFSword=1, SparringGloves=1, RecurveBow=1)),
    step("2-5", 24, 4, 6, 92, ["Rakan", "Annie", "Ekko", "Illaoi", "Xayah"],
         [U("Lucian"), U("Rakan")], [U("Annie")], loose(BFSword=1, SparringGloves=1, NeedlesslyLargeRod=1), "victory"),
    step("3-2", 32, 6, 10, 84, ["Annie", "Malzahar", "Ekko", "Karthus", "Sett"],
         [U("Lucian"), U("Rakan"), U("Annie", 2), U("Ekko")], [U("Malzahar")],
         loose(NeedlesslyLargeRod=2, TearOfTheGoddess=1), "victory"),
    step("4-1", 41, 7, 4, 76, ["Karthus", "Malzahar", "Annie", "Varus", "Briar"],
         [U("Annie", 2), U("Ekko"), U("Malzahar", 2), U("Karthus"), U("Lucian")], [U("Varus")],
         loose(TearOfTheGoddess=1, SparringGloves=1), "defeat"),
]


async def main(url, speed):
    async with websockets.connect(url) as ws:
        send = lambda m: ws.send(json.dumps(m))
        await send({"kind": "event", "payload": {"name": "match_start", "data": ""}})
        await send(info("summoner_name", "Gracz"))
        await send({"kind": "event", "payload": {"name": "match_state", "data": ""}})
        await send(info("match_state", {"in_progress": True}))
        for msgs in SCRIPT:
            for m in msgs:
                await send(m)
            print("→", msgs[0]["payload"]["value"])
            await asyncio.sleep(4 / speed)
        await asyncio.sleep(1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="ws://127.0.0.1:8765/ingest")
    ap.add_argument("--speed", type=float, default=1.0)
    a = ap.parse_args()
    asyncio.run(main(a.url, a.speed))
