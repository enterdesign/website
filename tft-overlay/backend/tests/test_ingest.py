import json

from app.ingest import apply
from app.models import GameState
from tests.conftest import info, unit


def test_docs_payloads():
    s = GameState()
    apply(s, {"kind": "info", "payload": {"info": {"me": {"gold": "27", "summoner_name": "Me"}}, "feature": "me"}})
    apply(s, info("xp", json.dumps({"level": 6, "current_xp": 4, "xp_max": 36})))
    apply(s, info("round_type", json.dumps({"stage": "3-2", "name": "Combat", "type": "PVP"})))
    apply(s, info("shop_pieces", json.dumps({
        "slot_1": {"name": "DA_Malzahar19", "traits": []}, "slot_2": {"name": "Sold"},
        "slot_3": {"name": "DA_Ekko19"}, "slot_4": {"name": ""}, "slot_5": {"name": "DA_Karthus19"}})))
    apply(s, info("board_pieces", json.dumps({"cell_1": unit("DA_Varus19", 2, "DA_GuinsoosRageblade")})))
    apply(s, info("bench_pieces", json.dumps({"cell_2": unit("DA_Annie19")})))
    apply(s, info("item_bench", json.dumps([
        {"summoner": "Other", "tag_line": "x", "bench_items": [{"name": "DA_Component_ChainVest", "count": 1}]},
        {"summoner": "Me", "tag_line": "y", "bench_items": [
            {"name": "DA_Component_BFSword", "count": 2}, {"name": "DA_Consumable_ItemRemover", "count": 5}]}])))
    assert (s.gold, s.level, s.xp_max, s.stage, s.round_type) == (27, 6, 36, "3-2", "PVP")
    assert s.shop == ["malzahar", None, "ekko", None, "karthus"]
    assert s.board[0].star == 2 and s.board[0].items == ["guinsoosrageblade"]
    assert s.bench[0].id == "annie"
    assert s.item_bench["bfsword"] == 2 and "chainvest" not in s.item_bench


def test_flat_and_snapshot_forms_and_streak():
    s = GameState(me="Me")
    apply(s, {"kind": "snapshot", "payload": {"me": {"gold": "5", "health": "80"}}})
    assert (s.gold, s.hp) == (5, 80)
    out = lambda o: info("round_outcome", json.dumps({"Me": {"outcome": o}}))
    apply(s, out("victory")); apply(s, out("victory"))
    assert s.streak == 2
    apply(s, out("defeat"))
    assert s.streak == -1


def test_match_start_resets_but_keeps_name():
    s = GameState(me="Me", gold=50, stage="4-1")
    apply(s, {"kind": "event", "payload": {"name": "match_start", "data": ""}})
    assert s.gold == 0 and s.stage == "1-1" and s.me == "Me" and s.match_epoch == 1


def test_unchanged_returns_false():
    s = GameState()
    assert apply(s, info("gold", "3")) is True
    assert apply(s, info("gold", "3")) is False
