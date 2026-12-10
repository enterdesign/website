"""Stałe zasady gry. Wartości oznaczone UNVERIFIED trzeba sprawdzić po każdym patchu."""

INTEREST_STEP = 10
INTEREST_MAX = 5

# Szansa na koszt postaci w slocie sklepu zależy od POZIOMU gracza (nie od rundy), w %.
# UNVERIFIED: tabela z pamięci, zmienia się między setami. Podmienić na dane z patcha.
SHOP_ODDS: dict[int, list[int]] = {
    1: [100, 0, 0, 0, 0], 2: [100, 0, 0, 0, 0], 3: [75, 25, 0, 0, 0],
    4: [55, 30, 15, 0, 0], 5: [45, 33, 20, 2, 0], 6: [30, 40, 25, 5, 0],
    7: [19, 30, 35, 15, 1], 8: [15, 20, 35, 25, 5], 9: [10, 15, 30, 30, 15],
    10: [5, 10, 20, 40, 25], 11: [1, 2, 12, 50, 35],
}

# Plan poziomów, gdy komp nie ma własnego. UNVERIFIED, tylko punkt wyjścia.
DEFAULT_LEVEL_PLAN: dict[str, int] = {"3-2": 6, "4-1": 7, "4-5": 8}


def interest(gold: int) -> int:
    return min(gold // INTEREST_STEP, INTEREST_MAX)


def hit_chance(level: int, cost: int, units_of_cost: int, slots: int = 5) -> float:
    """Szansa trafienia KONKRETNEJ postaci w jednym odświeżeniu sklepu.
    Pomija zmniejszanie puli kopii (przybliżenie)."""
    odds = SHOP_ODDS.get(level) or SHOP_ODDS[max(SHOP_ODDS)]
    if not 1 <= cost <= 5 or units_of_cost <= 0:
        return 0.0
    p_slot = odds[cost - 1] / 100 / units_of_cost
    return 1 - (1 - p_slot) ** slots
