"""Widok dla frontendu: jeden JSON opisujący wszystko, co UI ma pokazać."""
from __future__ import annotations

from .engine import advice
from .engine.scoring import reasons
from .engine.session import Session


def _unit_ref(sess: Session, uid: str, catalog: dict) -> None:
    info = sess.static.unit(uid)
    catalog["units"][uid] = {"name": info.name, "cost": info.cost, "icon": info.icon}


def _item_ref(sess: Session, iid: str, catalog: dict) -> None:
    info = sess.static.item(iid)
    catalog["items"][iid] = {"name": info.name, "icon": info.icon}


def build(sess: Session) -> dict:
    st = sess.state
    cat: dict = {"units": {}, "items": {}}
    best_star: dict[str, int] = {}
    for u in st.units():
        best_star[u.id] = max(best_star.get(u.id, 0), u.star)
        _unit_ref(sess, u.id, cat)

    comps = []
    for cs in sess.ranking:
        c = sess.comps[cs.comp_id]
        units = []
        for cu in c.units:
            _unit_ref(sess, cu.id, cat)
            for i in cu.items:
                _item_ref(sess, i, cat)
            units.append({"id": cu.id, "role": cu.role, "items": cu.items, "star": best_star.get(cu.id, 0)})
        comps.append({
            "id": c.id, "name": c.name, "tier": c.tier, "playstyle": c.playstyle,
            "avg_place": c.avg_place, "top4": c.top4,
            "score": round(cs.total * 100), "reasons": reasons(cs, c), "units": units,
        })

    basis = sess.comps.get(sess.basis_id) if sess.basis_id else None
    shop = items = econ = []
    if basis:
        shop = advice.shop_advice(st, basis, sess.static)
        items = advice.item_advice(st, basis, sess.static)
        econ = advice.econ_advice(st, basis, sess.static)
    for s in shop:
        if s["unit"]:
            _unit_ref(sess, s["unit"], cat)
    for t in items:
        for i in [t["item"], *t["parts"]]:
            _item_ref(sess, i, cat)

    return {
        "type": "snapshot",
        "source": sess.static.source,
        "match": {"in_match": st.in_match, "stage": st.stage, "gold": st.gold, "level": st.level,
                  "xp": st.xp, "xp_max": st.xp_max, "hp": st.hp, "streak": st.streak},
        "active": sess.active_id,
        "recommended": sess.recommended_id,
        "basis": sess.basis_id,
        "provisional": sess.active_id is None and sess.recommended_id is not None,
        "switch_hint": sess.switch_hint(),
        "comps": comps,
        "shop": shop, "items": items, "econ": econ,
        "catalog": cat,
    }
