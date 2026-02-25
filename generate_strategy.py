import json
from typing import Dict, List, Literal, Tuple

Action = Literal["HIT", "STAND", "DOUBLE", "SPLIT"]


def hard_total_action(total: int, dealer: int) -> Action:
    """
    Basic strategy for hard hands (2-card total dependent),
    6 decks, dealer hits soft 17, double on any 2-card hand, DAS, no surrender.
    """
    # 5–8: always hit
    if 5 <= total <= 8:
        return "HIT"

    # 9: double vs 3–6, otherwise hit
    if total == 9:
        if 3 <= dealer <= 6:
            return "DOUBLE"
        return "HIT"

    # 10: double vs 2–9, otherwise hit
    if total == 10:
        if 2 <= dealer <= 9:
            return "DOUBLE"
        return "HIT"

    # 11: double vs 2–11
    if total == 11:
        return "DOUBLE"

    # 12: stand vs 4–6, otherwise hit
    if total == 12:
        if 4 <= dealer <= 6:
            return "STAND"
        return "HIT"

    # 13–16: stand vs 2–6, otherwise hit
    if 13 <= total <= 16:
        if 2 <= dealer <= 6:
            return "STAND"
        return "HIT"

    # 17–21: always stand
    if 17 <= total <= 21:
        return "STAND"

    # Fallback (should not be reached for valid totals)
    return "HIT"


def soft_total_action(total: int, dealer: int) -> Action:
    """
    Basic strategy for soft hands (Ace counted as 11 in total),
    encoded as totals 13 (A-2) through 20 (A-9).
    """
    # Map total to conventional notation for readability in comments:
    # 13=A-2, 14=A-3, 15=A-4, 16=A-5, 17=A-6, 18=A-7, 19=A-8, 20=A-9

    # A-2 / A-3: double vs 5–6, otherwise hit
    if total in (13, 14):
        if 5 <= dealer <= 6:
            return "DOUBLE"
        return "HIT"

    # A-4 / A-5: double vs 4–6, otherwise hit
    if total in (15, 16):
        if 4 <= dealer <= 6:
            return "DOUBLE"
        return "HIT"

    # A-6: double vs 3–6, otherwise hit
    if total == 17:
        if 3 <= dealer <= 6:
            return "DOUBLE"
        return "HIT"

    # A-7:
    # - double vs 3–6
    # - stand vs 2,7,8
    # - hit vs 9,10,11
    if total == 18:
        if 3 <= dealer <= 6:
            return "DOUBLE"
        if dealer in (2, 7, 8):
            return "STAND"
        return "HIT"

    # A-8 / A-9: stand vs all
    if total in (19, 20):
        return "STAND"

    # Fallback
    return "HIT"


def pair_action(rank_value: int, dealer: int) -> Action:
    """
    Basic strategy for pairs (2-card, same rank),
    rank_value is 2–10 or 11 for A.
    """
    # 2,2 and 3,3: split vs 2–7, otherwise hit
    if rank_value in (2, 3):
        if 2 <= dealer <= 7:
            return "SPLIT"
        return "HIT"

    # 4,4: split vs 5–6, otherwise hit
    if rank_value == 4:
        if 5 <= dealer <= 6:
            return "SPLIT"
        return "HIT"

    # 5,5: treat as hard 10 — never split, same as hard 10
    if rank_value == 5:
        return hard_total_action(10, dealer)

    # 6,6: split vs 2–6, otherwise hit
    if rank_value == 6:
        if 2 <= dealer <= 6:
            return "SPLIT"
        return "HIT"

    # 7,7: split vs 2–7, otherwise hit
    if rank_value == 7:
        if 2 <= dealer <= 7:
            return "SPLIT"
        return "HIT"

    # 8,8: always split
    if rank_value == 8:
        return "SPLIT"

    # 9,9:
    # - split vs 2–6,8–9
    # - stand vs 7,10,11
    if rank_value == 9:
        if (2 <= dealer <= 6) or dealer in (8, 9):
            return "SPLIT"
        return "STAND"

    # 10,10: always stand (never split)
    if rank_value == 10:
        return "STAND"

    # A,A (11): always split
    if rank_value == 11:
        return "SPLIT"

    # Fallback
    return "HIT"


def build_strategy_entries() -> List[dict]:
    """
    Build a full list of strategy entries covering:
    - Hard totals 5–21
    - Soft totals 13–20 (A-2 through A-9)
    - Pairs 2–2 through A-A (rank_value 2–11)

    Dealer upcard values are 2–10, 11 for Ace.
    EV fields are left as null (None) to be filled later.
    """
    entries: List[dict] = []

    # Hard totals
    for total in range(5, 22):  # 5–21 inclusive
        for dealer in range(2, 12):  # 2–11 inclusive
            optimal = hard_total_action(total, dealer)
            entries.append(
                {
                    "player_type": "hard",
                    "player_value": total,
                    "dealer_upcard": dealer,
                    "optimal_action": optimal,
                    "ev_hit": None,
                    "ev_stand": None,
                    "ev_double": None,
                    "ev_split": None,
                }
            )

    # Soft totals: 13–20 (A-2 .. A-9)
    for total in range(13, 21):  # 13–20 inclusive
        for dealer in range(2, 12):
            optimal = soft_total_action(total, dealer)
            entries.append(
                {
                    "player_type": "soft",
                    "player_value": total,
                    "dealer_upcard": dealer,
                    "optimal_action": optimal,
                    "ev_hit": None,
                    "ev_stand": None,
                    "ev_double": None,
                    "ev_split": None,
                }
            )

    # Pairs: rank 2–10, 11 for Ace
    for rank_value in range(2, 12):  # 2–11 inclusive
        for dealer in range(2, 12):
            optimal = pair_action(rank_value, dealer)
            entries.append(
                {
                    "player_type": "pair",
                    "player_value": rank_value,
                    "dealer_upcard": dealer,
                    "optimal_action": optimal,
                    "ev_hit": None,
                    "ev_stand": None,
                    "ev_double": None,
                    "ev_split": None,
                }
            )

    return entries


def generate_strategy_json(path: str = "strategy.json") -> None:
    """Generate strategy.json on disk using the rules above."""
    entries = build_strategy_entries()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)
    print(f"Wrote {len(entries)} strategy entries to {path}")


if __name__ == "__main__":
    generate_strategy_json()

