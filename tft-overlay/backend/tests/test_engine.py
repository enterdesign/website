import json

from app.engine import advice
from app.engine.scoring import score_all
from tests.conftest import info, unit


def feed(sess, **kw):
    if "stage" in kw:
        sess.ingest(info("round_type", json.dumps({"stage": kw["stage"], "type": "PVP"})))
    if "gold" in kw:
        sess.ingest(info("gold", str(kw["gold"])))
    if "level" in kw:
        sess.ingest(info("xp", json.dumps({"level": kw["level"], "current_xp": 0, "xp_max": 10})))
    if "board" in kw:
        sess.ingest(info("board_pieces", json.dumps({f"cell_{i}": u for i, u in enumerate(kw["board"])})))
    if "bench" in kw:
        sess.ingest(info("bench_pieces", json.dumps({f"cell_{i}": u for i, u in enumerate(kw["bench"])})))
    if "shop" in kw:
        sess.ingest(info("shop_pieces", json.dumps({f"slot_{i}": {"name": n} for i, n in enumerate(kw["shop"], 1)})))
    if "loose" in kw:
        sess.ingest(info("summoner_name", "Me"))
        sess.ingest(info("item_bench", json.dumps([{"summoner": "Me", "bench_items": [
            {"name": n, "count": c} for n, c in kw["loose"].items()]}])))


def test_empty_state_uses_meta_prior(sess):
    assert sess.recommended_id == "arcanist-reroll"  # najlepszy avg_place


def test_items_steer_early_recommendation(sess):
    feed(sess, stage="2-1", loose={"DA_Component_BFSword": 1, "DA_Component_SparringGloves": 1,
                                   "DA_Component_RecurveBow": 1})
    top = sess.ranking[0]
    assert top.comp_id == "encore-fast8" and top.items > 0.3


def test_late_board_beats_prior_and_hysteresis_then_switch(sess):
    sess.select("encore-fast8")  # użytkownik jest w Encore
    feed(sess, stage="2-1", board=[unit("DA_Lucian19"), unit("DA_Rakan19")])
    assert sess.active_id == "encore-fast8"
    # zmiana planów: rośnie Arcanist
    arc = [unit("DA_Malzahar19", 2), unit("DA_Annie19", 2), unit("DA_Karthus19"), unit("DA_Ekko19")]
    feed(sess, stage="3-2", board=arc)
    assert sess.ranking[0].comp_id == "arcanist-reroll"
    assert sess.active_id == "encore-fast8"          # NIGDY nie zmieniamy sami
    hint = sess.switch_hint()
    assert hint and hint["to"] == "arcanist-reroll"


def test_recommendation_is_sticky_for_small_gain(sess):
    start = sess.recommended_id
    feed(sess, stage="2-1", board=[unit("DA_Lucian19")])
    assert sess.recommended_id == start


def test_provisional_basis_when_nothing_selected(sess):
    assert sess.active_id is None and sess.basis_id == sess.recommended_id


def test_new_match_clears_selection(sess):
    sess.select("encore-fast8")
    sess.ingest({"kind": "event", "payload": {"name": "match_start", "data": ""}})
    assert sess.active_id is None


def test_shop_advice(sess):
    feed(sess, gold=4, board=[unit("DA_Annie19"), unit("DA_Annie19")], shop=["DA_Annie19", "DA_Varus19", "DA_Briar19"])
    comp = sess.comps["arcanist-reroll"]
    s = advice.shop_advice(sess.state, comp, sess.static)
    assert s[0]["verdict"] == "buy" and s[1]["verdict"] == "maybe" and s[2]["verdict"] == "skip"
    assert s[2]["affordable"] is False  # Briar kosztuje 5


def test_item_craft_and_hold(sess):
    feed(sess, loose={"DA_Component_NeedlesslyLargeRod": 2, "DA_Component_TearOfTheGoddess": 1})
    tips = advice.item_advice(sess.state, sess.comps["arcanist-reroll"], sess.static)
    assert tips[0]["kind"] == "craft" and tips[0]["item"] == "rabadonsdeathcap"
    assert any(t["kind"] == "hold" and t["item"] == "archangelsstaff" for t in tips)


def test_econ_tips(sess):
    feed(sess, stage="3-2", gold=48, level=5)
    texts = [t["text"] for t in advice.econ_advice(sess.state, sess.comps["arcanist-reroll"], sess.static)]
    assert any("odsetek" in t for t in texts) and any("lvl 6" in t for t in texts)
