from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field

Role = Literal["carry", "core", "flex", "early"]


class CompUnit(BaseModel):
    id: str
    role: Role = "core"
    items: list[str] = Field(default_factory=list)  # target completed items (best in slot)


class Comp(BaseModel):
    id: str
    name: str
    tier: Literal["S", "A", "B", "C"] = "B"
    avg_place: float = 4.5
    top4: float = 0.5
    pick_rate: float = 0.0
    playstyle: Literal["standard", "fast8", "reroll"] = "standard"
    level_plan: dict[str, int] = Field(default_factory=dict)  # e.g. "4-1": 7
    units: list[CompUnit]


@dataclass
class Unit:
    id: str
    star: int = 1
    items: list[str] = field(default_factory=list)
    cell: str = ""


def parse_stage(stage: str) -> tuple[int, int]:
    try:
        a, b = stage.split("-")
        return int(a), int(b)
    except (ValueError, AttributeError):
        return 1, 1


@dataclass
class GameState:
    match_epoch: int = 0
    in_match: bool = False
    me: str = ""
    stage: str = "1-1"
    round_type: str = ""
    gold: int = 0
    level: int = 1
    xp: int = 0
    xp_max: int = 0
    hp: int = 100
    rank: int = 0
    streak: int = 0  # >0 win streak, <0 loss streak
    shop: list[str | None] = field(default_factory=list)
    board: list[Unit] = field(default_factory=list)
    bench: list[Unit] = field(default_factory=list)
    item_bench: dict[str, int] = field(default_factory=dict)  # local player

    @property
    def stage_pos(self) -> float:
        major, minor = parse_stage(self.stage)
        return major + (minor - 1) / 7

    def units(self) -> list[Unit]:
        return [*self.board, *self.bench]
