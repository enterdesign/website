"""Concrete advice for the selected (or recommended) comp."""
from __future__ import annotations

from collections import Counter

from .. import rules
from ..models import Comp, GameState, parse_stage
from ..staticdata import Static
from .scoring import copies, owned_items


def shop_advice(state: GameState, comp: Comp, static: Static) -> list[dict]:
    own = copies(state)
    roles = {u.id: u.role for u in comp.units}
    out = []
    for slot, uid in enumerate(state.shop):
        if uid is None:
            out.append({"slot": slot, "unit": None, "verdict": "sold", "reason": "bought", "affordable": True})
            continue
        cost = static.unit(uid).cost
        role = roles.get(uid)
        if role in ("carry", "core"):
            verdict, reason = "buy", "carry" if role == "carry" else "core"
            if own.get(uid, 0) == 2:
                reason = "→ 2★"
        elif role:
            verdict, reason = "maybe", "flex"
        elif own.get(uid, 0) >= 2:
            verdict, reason = "maybe", "pair"
        else:
            verdict, reason = "skip", "off-comp"
        out.append({"slot": slot, "unit": uid, "verdict": verdict, "reason": reason,
                    "affordable": cost is None or cost <= state.gold})
    return out


def item_advice(state: GameState, comp: Comp, static: Static, limit: int = 3) -> list[dict]:
    on_units, loose = owned_items(state)
    parts = Counter({k: v for k, v in loose.items() if static.is_component(k)})
    done = Counter(on_units) + Counter({k: v for k, v in loose.items() if not static.is_component(k)})
    tips = []
    for cu in sorted(comp.units, key=lambda u: ["carry", "core", "flex", "early"].index(u.role)):
        for item in cu.items:
            if done[item] > 0:
                done[item] -= 1
                continue
            comps_ = static.item(item).components
            if not comps_:
                continue
            need = Counter(comps_)
            if all(parts[k] >= n for k, n in need.items()):
                parts.subtract(need)
                tips.append({"kind": "craft", "item": item, "parts": comps_, "unit": cu.id})
            else:
                miss = [k for k, n in need.items() if parts[k] < n]
                if len(miss) < len(need):  # at least one component in hand: hold it
                    tips.append({"kind": "hold", "item": item, "parts": comps_, "unit": cu.id, "missing": miss})
    return tips[:limit]


def econ_advice(state: GameState, comp: Comp, static: Static) -> list[dict]:
    tips: list[dict] = []
    gold, major = state.gold, parse_stage(state.stage)[0]
    if gold < rules.INTEREST_STEP * rules.INTEREST_MAX:
        gap = (gold // rules.INTEREST_STEP + 1) * rules.INTEREST_STEP - gold
        if gap <= 3:
            tips.append({"tone": "info", "text": f"{gap} gold to next interest (+{rules.interest(gold) + 1})"})
    plan = comp.level_plan or rules.DEFAULT_LEVEL_PLAN
    cur = state.stage_pos
    due = [(st, lv) for st, lv in plan.items() if parse_stage(st)[0] + (parse_stage(st)[1] - 1) / 7 <= cur]
    if due and state.level < max(lv for _, lv in due):
        st, lv = max(due, key=lambda x: x[1])
        tips.append({"tone": "warn", "text": f"Plan: level {lv} by {st}, you are {state.level}"})
    else:
        nxt = [(st, lv) for st, lv in plan.items() if (st, lv) not in due]
        if nxt:
            st, lv = min(nxt, key=lambda x: parse_stage(x[0]))
            tips.append({"tone": "info", "text": f"Next target: level {lv} at {st}"})
    if state.hp <= 35 and major >= 4:
        tips.append({"tone": "warn", "text": f"HP {state.hp}: consider rolling down"})
    if abs(state.streak) >= 3:
        word = "win" if state.streak > 0 else "loss"
        tips.append({"tone": "info", "text": f"{abs(state.streak)} {word} streak"})
    carry = next((u for u in comp.units if u.role == "carry"), None)
    if carry and carry.id in static.units and static.unit(carry.id).cost:
        info = static.unit(carry.id)
        p = rules.hit_chance(state.level, info.cost, static.units_of_cost(info.cost))
        if p > 0:
            tips.append({"tone": "info", "text": f"{info.name}: ~{round(p * 100)}% per roll (level {state.level})"})
    return tips[:4]
