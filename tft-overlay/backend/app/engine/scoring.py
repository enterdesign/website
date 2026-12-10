"""Ocena dopasowania kompa do aktualnego stanu gry.

score = w_board * board + w_items * items + w_prior * prior   (każdy składnik 0..1)
Wagi zależą od etapu: na początku decyduje meta i itemy (jeszcze nic nie jest
"zainwestowane"), później liczy się to, co faktycznie leży na planszy i ławce.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from ..models import Comp, GameState
from ..staticdata import Static

ROLE_WEIGHT = {"carry": 4.0, "core": 2.5, "flex": 1.0, "early": 1.0}
STAR_COPIES = {1: 1, 2: 3, 3: 9}
PROGRESS = {0: 0.0, 1: 0.45, 2: 0.7}  # >=3 kopii-równoważników = 1.0


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def copies(state: GameState) -> Counter:
    c: Counter = Counter()
    for u in state.units():
        c[u.id] += STAR_COPIES.get(u.star, 1)
    return c


def stage_weights(stage_pos: float) -> tuple[float, float, float]:
    t = clamp((stage_pos - 2.0) / 2.5)
    return 0.15 + 0.45 * t, 0.35 - 0.10 * t, 0.50 - 0.35 * t  # board, items, prior


def prior(comp: Comp) -> float:
    return clamp((4.8 - comp.avg_place) / 1.0)  # 3.8 -> 1.0, 4.8 -> 0.0


def owned_items(state: GameState) -> tuple[Counter, Counter]:
    """(gotowe itemy założone na jednostkach, itemy luzem na ławce itemów)."""
    on_units: Counter = Counter(i for u in state.units() for i in u.items)
    return on_units, Counter(state.item_bench)


def items_progress(comp: Comp, state: GameState, static: Static) -> tuple[float, int, int]:
    """Zwraca (0..1, ile BiS ukończonych, ile BiS w sumie)."""
    on_units, loose = owned_items(state)
    parts = Counter({k: v for k, v in loose.items() if static.is_component(k)})
    wearers = {(u.id, i) for u in state.units() for i in u.items}
    total = done = 0
    score = 0.0
    for cu in comp.units:
        for item in cu.items:
            total += 1
            if (cu.id, item) in wearers or loose.get(item, 0) > 0:
                score += 1.0
                done += 1
            elif on_units.get(item, 0) > 0:
                score += 0.4  # złożony, ale na innej jednostce
            else:
                need = Counter(static.item(item).components)
                have = sum(min(parts[k], n) for k, n in need.items())
                score += 0.8 * have / len(need) if need else 0.0
    return (score / total if total else 0.5), done, total


@dataclass
class CompScore:
    comp_id: str
    total: float
    board: float
    items: float
    prior: float
    have: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    items_done: int = 0
    items_total: int = 0


def score_comp(comp: Comp, state: GameState, static: Static) -> CompScore:
    own = copies(state)
    wsum = sum(ROLE_WEIGHT[u.role] for u in comp.units) or 1.0
    board = 0.0
    have, missing = [], []
    for u in comp.units:
        c = own.get(u.id, 0)
        board += ROLE_WEIGHT[u.role] * (PROGRESS.get(c, 1.0) if c < 3 else 1.0)
        (have if c else missing).append(u.id)
    board /= wsum
    items, done, total = items_progress(comp, state, static)
    pr = prior(comp)
    wb, wi, wp = stage_weights(state.stage_pos)
    return CompScore(comp.id, wb * board + wi * items + wp * pr, board, items, pr, have, missing, done, total)


def score_all(comps: list[Comp], state: GameState, static: Static) -> list[CompScore]:
    return sorted((score_comp(c, state, static) for c in comps), key=lambda s: -s.total)


def reasons(cs: CompScore, comp: Comp) -> list[str]:
    core = [u for u in comp.units if u.role in ("carry", "core")]
    got = sum(1 for u in core if u.id in cs.have)
    out = []
    if got:
        out.append(f"masz {got}/{len(core)} rdzenia")
    if cs.items_total and cs.items_done:
        out.append(f"{cs.items_done}/{cs.items_total} itemów BiS")
    elif cs.items > 0.3:
        out.append("pasujące komponenty")
    if not out:
        out.append(f"meta: śr. miejsce {comp.avg_place:.2f}")
    return out[:2]
