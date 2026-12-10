"""Stan sesji: wybór użytkownika + stabilna rekomendacja.

Zasady:
- aplikacja NIGDY sama nie zmienia wybranego kompa (`active_id` ustawia tylko użytkownik),
- rekomendacja zmienia się z histerezą, żeby nie skakała co rundę,
- podpowiedzi liczone są względem wybranego kompa, a gdy nic nie wybrano, względem rekomendowanego.
"""
from __future__ import annotations

from ..ingest import apply
from ..models import Comp, GameState
from ..staticdata import Static
from .scoring import CompScore, score_all

MARGIN = 0.07        # minimalna przewaga, żeby w ogóle rozważyć zmianę
CONFIRM_STAGES = 2   # tyle różnych rund przewaga musi się utrzymać (lub 2×MARGIN od razu)


class Session:
    def __init__(self, static: Static, comps: list[Comp]):
        self.static = static
        self.comps = {c.id: c for c in comps}
        self.state = GameState()
        self.active_id: str | None = None
        self.recommended_id: str | None = None
        self.ranking: list[CompScore] = []
        self._epoch = 0
        self._challenger: str | None = None
        self._stages: set[str] = set()
        self.evaluate()

    # --- wejścia ---
    def ingest(self, msg: dict) -> bool:
        changed = apply(self.state, msg)
        if self.state.match_epoch != self._epoch:  # nowy mecz: wybór i rekomendacja od zera
            self._epoch = self.state.match_epoch
            self.active_id = self.recommended_id = self._challenger = None
        if changed:
            self.evaluate()
        return changed

    def select(self, comp_id: str | None) -> bool:
        if comp_id is not None and comp_id not in self.comps:
            return False
        self.active_id = comp_id
        return True

    # --- ocena ---
    def evaluate(self) -> None:
        self.ranking = score_all(list(self.comps.values()), self.state, self.static)
        if not self.ranking:
            return
        top = self.ranking[0]
        by_id = {s.comp_id: s for s in self.ranking}
        rec = self.recommended_id
        if rec not in by_id:
            self.recommended_id, self._challenger = top.comp_id, None
        elif top.comp_id != rec:
            gain = top.total - by_id[rec].total
            if gain >= 2 * MARGIN:
                self._promote(top.comp_id)
            elif gain >= MARGIN:
                if self._challenger != top.comp_id:
                    self._challenger, self._stages = top.comp_id, set()
                self._stages.add(self.state.stage)
                if len(self._stages) >= CONFIRM_STAGES:
                    self._promote(top.comp_id)
            else:
                self._challenger = None
        else:
            self._challenger = None

    def _promote(self, comp_id: str) -> None:
        self.recommended_id, self._challenger, self._stages = comp_id, None, set()

    # --- widok ---
    @property
    def basis_id(self) -> str | None:
        return self.active_id or self.recommended_id

    def score_of(self, comp_id: str) -> CompScore | None:
        return next((s for s in self.ranking if s.comp_id == comp_id), None)

    def switch_hint(self) -> dict | None:
        if not (self.active_id and self.recommended_id) or self.active_id == self.recommended_id:
            return None
        a, r = self.score_of(self.active_id), self.score_of(self.recommended_id)
        if not a or not r or r.total - a.total < MARGIN:
            return None
        return {"to": self.recommended_id, "gain": round((r.total - a.total) * 100)}
