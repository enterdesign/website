from app.config import DATA_DIR
from app.meta import load_comps
from app.staticdata import from_cdragon, snapshot

RAW = {  # same shape as Community Dragon's cdragon/tft/en_us.json (verified against live data)
    "sets": {
        "17": {"champions": [
            {"apiName": "TFT17_Briar", "name": "Briar", "cost": 1, "traits": ["Anima"],
             "tileIcon": "assets/characters/tft17_briar/hud/tft17_briar_square.tex"},
            {"apiName": "TFT_BlueGolem", "name": "Golem", "cost": 1, "traits": []},      # monster
            {"apiName": "TFT17_MissFortuneTraitClone", "name": "MF", "cost": 3, "traits": ["X"]},  # clone
        ] + [{"apiName": f"TFT17_Unit{chr(97 + i)}", "name": f"Unit {i}", "cost": 2, "traits": ["T"]} for i in range(25)]},
        "18": {"champions": [{"apiName": "TFT_BlueGolem", "name": "Golem", "cost": 1, "traits": []}]},  # placeholder
    },
    "items": [
        {"apiName": "TFT_Item_BFSword", "name": "B.F. Sword", "composition": [], "icon": "assets/x/bf.tex"},
        {"apiName": "TFT_Item_InfinityEdge", "name": "Infinity Edge",
         "composition": ["TFT_Item_BFSword", "TFT_Item_SparringGloves"]},
        {"apiName": "TFT6_Merc_X", "name": "Gimmick", "composition": []},
    ],
}


def test_from_cdragon_picks_live_set_and_filters_noise():
    st = from_cdragon(RAW)
    assert st.set_number == 17 and "briar" in st.units and "bluegolem" not in st.units
    assert "missfortunetraitclone" not in st.units
    assert st.unit("briar").icon.endswith("tft17_briar_square.png")
    assert st.item("infinityedge").components == ["bfsword", "sparringgloves"]
    assert st.is_component("bfsword") and "merc_x" not in st.items


def test_bundled_snapshot_and_sample_comps_are_consistent():
    st = snapshot()
    assert st.set_number and len(st.units) >= 50
    for comp in load_comps(DATA_DIR):
        for u in comp.units:
            assert u.id in st.units, f"{comp.id}: unknown unit {u.id}"
            assert all(i in st.items for i in u.items), f"{comp.id}: unknown item in {u.id}"
