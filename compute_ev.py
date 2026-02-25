import json
import os
import random
from dataclasses import dataclass
from typing import Dict, List, Literal, Optional, Tuple

Action = Literal["HIT", "STAND", "DOUBLE", "SPLIT"]


CARD_RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
CARD_VALUES = {
    "A": 11,
    "2": 2,
    "3": 3,
    "4": 4,
    "5": 5,
    "6": 6,
    "7": 7,
    "8": 8,
    "9": 9,
    "10": 10,
    "J": 10,
    "Q": 10,
    "K": 10,
}


def draw_card() -> str:
    return random.choice(CARD_RANKS)


def hand_is_pair(cards: List[str]) -> bool:
    return len(cards) == 2 and CARD_VALUES[cards[0]] == CARD_VALUES[cards[1]]


def hand_total(cards: List[str]) -> Tuple[int, bool]:
    total = sum(CARD_VALUES[c] for c in cards)
    aces = sum(1 for c in cards if c == "A")
    soft = False
    while total > 21 and aces > 0:
        total -= 10
        aces -= 1
    if any(c == "A" for c in cards) and total <= 21:
        raw_total = sum(CARD_VALUES[c] for c in cards)
        if raw_total != total:
            soft = raw_total - total >= 10
        else:
            soft = True
    return total, soft


def classify_player_hand(cards: List[str]) -> Tuple[str, int]:
    if hand_is_pair(cards):
        return "pair", CARD_VALUES[cards[0]]

    total, is_soft = hand_total(cards)
    if is_soft and total <= 21 and any(c == "A" for c in cards):
        return "soft", total
    return "hard", total


def upcard_value(card: str) -> int:
    if card == "A":
        return 11
    return CARD_VALUES[card]


@dataclass
class StrategyEntry:
    player_type: str
    player_value: int
    dealer_upcard: int
    optimal_action: Action


def load_strategy_entries(path: str) -> List[Dict]:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Strategy file not found at '{path}'.")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_policy(entries: List[Dict]) -> Dict[Tuple[str, int, int], Action]:
    policy: Dict[Tuple[str, int, int], Action] = {}
    for e in entries:
        key = (e["player_type"], int(e["player_value"]), int(e["dealer_upcard"]))
        policy[key] = e["optimal_action"]
    return policy


def dealer_play(dealer_cards: List[str]) -> int:
    """Simulate dealer play under H17 rules. Return final total (>=17) or >21 for bust."""
    while True:
        total, soft = hand_total(dealer_cards)
        if total > 21:
            return total
        if total > 17:
            return total
        if total == 17:
            if soft:
                dealer_cards.append(draw_card())
                continue
            return total
        dealer_cards.append(draw_card())


def settle_hand(player_cards: List[str], dealer_cards: List[str], bet: float) -> float:
    """Return profit in units of the original bet."""
    p_total, _ = hand_total(player_cards)
    if p_total > 21:
        return -bet

    d_total, _ = hand_total(dealer_cards)
    if d_total > 21:
        return bet

    if p_total > d_total:
        return bet
    if p_total < d_total:
        return -bet
    return 0.0


def play_optimal_from_state(
    player_cards: List[str],
    dealer_upcard: str,
    policy: Dict[Tuple[str, int, int], Action],
    allow_split: bool,
) -> float:
    """Play out a hand following the policy chart, returning profit with bet = 1."""
    while True:
        p_type, p_val = classify_player_hand(player_cards)
        d_val = upcard_value(dealer_upcard)
        key = (p_type, p_val, d_val)
        action = policy.get(key, "HIT")

        # Restrict splits according to allow_split flag
        if action == "SPLIT" and allow_split and hand_is_pair(player_cards):
            return play_split(player_cards, dealer_upcard, policy)
        if action == "SPLIT":
            action = "HIT"

        if action == "STAND":
            dealer_cards = [dealer_upcard, draw_card()]
            dealer_play(dealer_cards)
            return settle_hand(player_cards, dealer_cards, bet=1.0)
        if action == "DOUBLE" and len(player_cards) == 2:
            player_cards.append(draw_card())
            dealer_cards = [dealer_upcard, draw_card()]
            dealer_play(dealer_cards)
            return settle_hand(player_cards, dealer_cards, bet=2.0)

        # Fallback: treat as hit
        player_cards.append(draw_card())
        p_total, _ = hand_total(player_cards)
        if p_total > 21:
            return -1.0


def play_split(
    player_cards: List[str],
    dealer_upcard: str,
    policy: Dict[Tuple[str, int, int], Action],
    max_hands: int = 4,
) -> float:
    """Play a split, with possible resplits up to max_hands."""
    rank = player_cards[0]
    hands: List[List[str]] = [[rank], [rank]]
    profits: float = 0.0

    for i in range(len(hands)):
        hand = hands[i]
        # Give each split hand one additional card
        hand.append(draw_card())
        # For simplicity, do not resplit; just play each hand optimally without further splits
        profit = play_optimal_from_state(
            hand, dealer_upcard, policy, allow_split=False
        )
        profits += profit
    return profits


def generate_initial_combos() -> Dict[Tuple[str, int], List[Tuple[str, str]]]:
    """Precompute all 2-card combinations classified by (player_type, player_value)."""
    combos: Dict[Tuple[str, int], List[Tuple[str, str]]] = {}
    for c1 in CARD_RANKS:
        for c2 in CARD_RANKS:
            cards = [c1, c2]
            p_type, p_val = classify_player_hand(cards)
            key = (p_type, p_val)
            combos.setdefault(key, []).append((c1, c2))
    return combos


def sample_initial_hand(player_type: str, player_value: int, combos_map) -> Optional[List[str]]:
    key = (player_type, player_value)
    combos = combos_map.get(key)
    if not combos:
        return None
    c1, c2 = random.choice(combos)
    return [c1, c2]


def dealer_upcard_from_value(v: int) -> str:
    if v == 11:
        return "A"
    if v == 10:
        return random.choice(["10", "J", "Q", "K"])
    return str(v)


def estimate_ev_for_action(
    player_type: str,
    player_value: int,
    dealer_up_val: int,
    action: Action,
    policy: Dict[Tuple[str, int, int], Action],
    combos_map,
    n_trials: int,
) -> Optional[float]:
    # Basic sanity: split only for pairs; otherwise skip
    if action == "SPLIT" and player_type != "pair":
        return None

    total_profit = 0.0
    valid_trials = 0
    for _ in range(n_trials):
        player_cards = sample_initial_hand(player_type, player_value, combos_map)
        if player_cards is None:
            continue
        dealer_up = dealer_upcard_from_value(dealer_up_val)

        # Dealer hole card, to account for natural blackjack
        dealer_hole = draw_card()
        dealer_cards = [dealer_up, dealer_hole]

        # Check for dealer/player naturals
        p_total, _ = hand_total(player_cards)
        d_total, _ = hand_total(dealer_cards)
        player_blackjack = (
            p_total == 21 and len(player_cards) == 2 and hand_is_pair(["A", "10"]) is False
        )
        dealer_blackjack = d_total == 21 and len(dealer_cards) == 2

        if dealer_blackjack or player_blackjack:
            # Standard 3:2 payout for player blackjack
            if player_blackjack and not dealer_blackjack:
                profit = 1.5
            elif dealer_blackjack and not player_blackjack:
                profit = -1.0
            else:
                profit = 0.0
        else:
            if action == "STAND":
                dealer_play(dealer_cards)
                profit = settle_hand(player_cards, dealer_cards, bet=1.0)
            elif action == "HIT":
                # One forced hit, then optimal thereafter
                player_cards.append(draw_card())
                p_total_after, _ = hand_total(player_cards)
                if p_total_after > 21:
                    profit = -1.0
                else:
                    profit = play_optimal_from_state(
                        player_cards, dealer_up, policy, allow_split=True
                    )
            elif action == "DOUBLE":
                if len(player_cards) != 2:
                    # Conceptually only for 2-card hands; skip this state
                    continue
                player_cards.append(draw_card())
                p_total_after, _ = hand_total(player_cards)
                if p_total_after > 21:
                    profit = -2.0
                else:
                    dealer_play(dealer_cards)
                    profit = settle_hand(player_cards, dealer_cards, bet=2.0)
            elif action == "SPLIT":
                if not hand_is_pair(player_cards):
                    continue
                profit = play_split(player_cards, dealer_up, policy)
            else:
                continue

        total_profit += profit
        valid_trials += 1

    if valid_trials == 0:
        return None
    return total_profit / valid_trials


def main(
    strategy_path: str = "strategy.json",
    output_path: str = "strategy_with_ev.json",
    n_trials_per_action: int = 20000,
) -> None:
    print("Loading strategy from", strategy_path)
    entries = load_strategy_entries(strategy_path)
    policy = build_policy(entries)
    combos_map = generate_initial_combos()

    print("Estimating EVs via Monte Carlo simulation...")
    print(f"Trials per action: {n_trials_per_action}")

    updated_entries: List[Dict] = []
    total = len(entries)
    for idx, e in enumerate(entries, start=1):
        pt = e["player_type"]
        pv = int(e["player_value"])
        du = int(e["dealer_upcard"])

        print(f"[{idx}/{total}] {pt} {pv} vs {du}")

        for action in ["HIT", "STAND", "DOUBLE", "SPLIT"]:
            ev_field = f"ev_{action.lower()}"
            ev = estimate_ev_for_action(pt, pv, du, action, policy, combos_map, n_trials_per_action)
            e[ev_field] = ev

        updated_entries.append(e)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(updated_entries, f, indent=2)

    print("Done. EV-annotated strategy written to", output_path)


if __name__ == "__main__":
    # You can tweak n_trials_per_action if you want faster but noisier estimates.
    main()

