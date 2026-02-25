import json
import os
import random
from dataclasses import dataclass, asdict
from typing import Dict, List, Literal, Optional, Tuple

Action = Literal["HIT", "STAND", "DOUBLE", "SPLIT"]


@dataclass
class StrategyEntry:
    """Represents basic-strategy info for a single (player, dealer) situation."""

    player_type: str  # "hard", "soft", or "pair"
    player_value: int  # hard total, soft total, or pair rank (2-11)
    dealer_upcard: int  # 2-11, where 11 is Ace
    optimal_action: Action
    ev_hit: Optional[float] = None
    ev_stand: Optional[float] = None
    ev_double: Optional[float] = None
    ev_split: Optional[float] = None

    @property
    def optimal_ev(self) -> Optional[float]:
        """Return the EV of the optimal action, if provided."""
        if self.optimal_action == "HIT":
            return self.ev_hit
        if self.optimal_action == "STAND":
            return self.ev_stand
        if self.optimal_action == "DOUBLE":
            return self.ev_double
        if self.optimal_action == "SPLIT":
            return self.ev_split
        return None

    def ev_for_action(self, action: Action) -> Optional[float]:
        """Return EV for a specific action."""
        if action == "HIT":
            return self.ev_hit
        if action == "STAND":
            return self.ev_stand
        if action == "DOUBLE":
            return self.ev_double
        if action == "SPLIT":
            return self.ev_split
        return None


def load_strategy(path: str) -> Dict[Tuple[str, int, int], StrategyEntry]:
    """
    Load basic strategy from a JSON file.

    Expected JSON structure:
    [
      {
        "player_type": "hard" | "soft" | "pair",
        "player_value": 16,
        "dealer_upcard": 10,
        "optimal_action": "STAND",
        "ev_hit": -0.54,
        "ev_stand": -0.48,
        "ev_double": null,
        "ev_split": null
      },
      ...
    ]
    """
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Strategy file not found at '{path}'. "
            f"Please create it with the expected JSON format."
        )

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    strategy: Dict[Tuple[str, int, int], StrategyEntry] = {}
    for entry in data:
        se = StrategyEntry(
            player_type=entry["player_type"],
            player_value=int(entry["player_value"]),
            dealer_upcard=int(entry["dealer_upcard"]),
            optimal_action=entry["optimal_action"],
            ev_hit=entry.get("ev_hit"),
            ev_stand=entry.get("ev_stand"),
            ev_double=entry.get("ev_double"),
            ev_split=entry.get("ev_split"),
        )
        key = (se.player_type, se.player_value, se.dealer_upcard)
        strategy[key] = se

    return strategy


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

EV_SIGNIFICANCE_THRESHOLD = 0.10


def clear_screen() -> None:
    """Clear the terminal so the current question appears at the top."""
    os.system("cls" if os.name == "nt" else "clear")


def draw_card() -> str:
    """Draw a random card from a fresh 6‑deck shoe (rank only, suit ignored)."""
    # For training the decision only, treating draws as i.i.d. ranks is sufficient.
    return random.choice(CARD_RANKS)


def hand_is_pair(cards: List[str]) -> bool:
    return len(cards) == 2 and CARD_VALUES[cards[0]] == CARD_VALUES[cards[1]]


def hand_total(cards: List[str]) -> Tuple[int, bool]:
    """Return (total, is_soft)."""
    total = sum(CARD_VALUES[c] for c in cards)
    aces = sum(1 for c in cards if c == "A")
    soft = False
    # Count aces as 1 instead of 11 as needed.
    while total > 21 and aces > 0:
        total -= 10
        aces -= 1
    # Soft if we still have an ace counted as 11
    if any(c == "A" for c in cards) and total <= 21:
        # Recompute to check if at least one ace is still 11
        raw_total = sum(CARD_VALUES[c] for c in cards)
        if raw_total != total:
            # At least one ace was reduced to 1, but there might be another
            # still counted as 11; approximate softness by this condition:
            soft = raw_total - total >= 10
        else:
            soft = True
    return total, soft


def classify_player_hand(cards: List[str]) -> Tuple[str, int]:
    """
    Map raw cards to strategy key:
    - ("pair", rank_value) for pairs
    - ("soft", total) for soft hands (with an ace counted as 11)
    - ("hard", total) otherwise
    """
    if hand_is_pair(cards):
        return "pair", CARD_VALUES[cards[0]]

    total, is_soft = hand_total(cards)
    if is_soft and total <= 21 and any(c == "A" for c in cards):
        return "soft", total
    return "hard", total


def upcard_value(card: str) -> int:
    """Return dealer upcard value for strategy lookup (2‑11, where 11 is Ace)."""
    if card == "A":
        return 11
    return CARD_VALUES[card]


@dataclass
class QuizStats:
    total_questions: int = 0
    correct_answers: int = 0

    hard_questions: int = 0
    hard_correct: int = 0

    soft_questions: int = 0
    soft_correct: int = 0

    pair_questions: int = 0
    pair_correct: int = 0

    def update(self, player_type: str, correct: bool) -> None:
        self.total_questions += 1
        if correct:
            self.correct_answers += 1

        if player_type == "hard":
            self.hard_questions += 1
            if correct:
                self.hard_correct += 1
        elif player_type == "soft":
            self.soft_questions += 1
            if correct:
                self.soft_correct += 1
        elif player_type == "pair":
            self.pair_questions += 1
            if correct:
                self.pair_correct += 1

    def accuracy(self, correct: int, total: int) -> float:
        if total == 0:
            return 0.0
        return correct / total * 100.0

    def summary_lines(self) -> List[str]:
        lines = []
        lines.append(
            f"Overall: {self.correct_answers}/{self.total_questions} "
            f"({self.accuracy(self.correct_answers, self.total_questions):.1f}% correct)"
        )
        lines.append(
            f"Hard:   {self.hard_correct}/{self.hard_questions} "
            f"({self.accuracy(self.hard_correct, self.hard_questions):.1f}% correct)"
        )
        lines.append(
            f"Soft:   {self.soft_correct}/{self.soft_questions} "
            f"({self.accuracy(self.soft_correct, self.soft_questions):.1f}% correct)"
        )
        lines.append(
            f"Pairs:  {self.pair_correct}/{self.pair_questions} "
            f"({self.accuracy(self.pair_correct, self.pair_questions):.1f}% correct)"
        )
        return lines


def load_stats(path: str) -> QuizStats:
    if not os.path.exists(path):
        return QuizStats()
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return QuizStats(**raw)


def save_stats(path: str, stats: QuizStats) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(asdict(stats), f, indent=2)


def format_cards(cards: List[str]) -> str:
    return "-".join(cards)


def prompt_action(allowed_actions: List[Action]) -> Action:
    """Prompt user for an action using keyboard shortcuts."""
    shortcut_map = {
        "h": "HIT",
        "s": "STAND",
        "d": "DOUBLE",
        "p": "SPLIT",
    }
    allowed_shortcuts = {
        k: v for k, v in shortcut_map.items() if v in allowed_actions
    }

    prompt_parts = []
    if "HIT" in allowed_actions:
        prompt_parts.append("[H]it")
    if "STAND" in allowed_actions:
        prompt_parts.append("[S]tand")
    if "DOUBLE" in allowed_actions:
        prompt_parts.append("[D]ouble")
    if "SPLIT" in allowed_actions:
        prompt_parts.append("S[p]lit")

    prompt = " / ".join(prompt_parts) + " ? "

    while True:
        choice = input(prompt).strip().lower()
        if choice in allowed_shortcuts:
            return allowed_shortcuts[choice]  # type: ignore[return-value]
        print("Invalid choice. Please try again.")


def run_quiz(
    strategy_path: str = "strategy_with_ev.json",
    stats_path: str = "quiz_stats.json",
) -> None:
    try:
        strategy = load_strategy(strategy_path)
    except FileNotFoundError as e:
        print(e)
        return

    stats = load_stats(stats_path)
    last_result_summary: Optional[str] = None

    try:
        clear_screen()
        print("Blackjack Basic Strategy Trainer")
        print(
            "Rules: 6 decks, dealer hits soft 17, double on any 2‑card hand, "
            "DAS, no surrender."
        )
        print("Loading strategy from:", strategy_path)
        print("\nPress Ctrl+C to quit at any time.")
        print("---------------------------------------------------------")

        while True:
            # Clear screen so the new question appears at the top
            clear_screen()
            print("Blackjack Basic Strategy Trainer")
            print(
                "Rules: 6 decks, dealer hits soft 17, double on any 2‑card hand, "
                "DAS, no surrender."
            )
            print("Press Ctrl+C to quit at any time.")
            print("---------------------------------------------------------")

            # Show running stats and last question before presenting the next one
            print("Current stats:")
            for line in stats.summary_lines():
                print("  " + line)
            if last_result_summary:
                print("---------------------------------------------------------")
                print("Last question:")
                print(last_result_summary)
            print("---------------------------------------------------------")

            # Deal a random player hand (2 cards) and dealer upcard
            player_cards = [draw_card(), draw_card()]
            dealer_card = draw_card()

            player_type, player_value = classify_player_hand(player_cards)
            dealer_val = upcard_value(dealer_card)

            key = (player_type, player_value, dealer_val)
            entry = strategy.get(key)

            # If this exact combo is not in the chart, skip it.
            if entry is None:
                continue

            # Determine allowed actions for this quiz question
            allowed_actions: List[Action] = ["HIT", "STAND"]
            # Double allowed on any 2‑card hand
            if len(player_cards) == 2:
                allowed_actions.append("DOUBLE")
            # Split allowed only when pair
            if player_type == "pair":
                allowed_actions.append("SPLIT")

            print()
            print(
                f"Player: {format_cards(player_cards)} "
                f"({player_type} {player_value})  |  Dealer: {dealer_card}"
            )

            user_action = prompt_action(allowed_actions)

            correct = user_action == entry.optimal_action
            stats.update(player_type, correct)

            optimal_ev = entry.optimal_ev
            chosen_ev = entry.ev_for_action(user_action)
            ev_diff_str = ""
            if optimal_ev is not None and chosen_ev is not None:
                diff = optimal_ev - chosen_ev
                # Positive diff means how much EV you left on the table
                ev_diff_str = f"EV difference vs optimal: {diff:+.3f}"

            if correct:
                print("✅ Correct!")
            else:
                print("❌ Incorrect.")

            print(
                f"Optimal action: {entry.optimal_action}"
                + (f"  |  Your action: {user_action}" if not correct else "")
            )
            if ev_diff_str:
                print(ev_diff_str)

            # Show EV for every available option (when known)
            print("EVs (per 1 unit base bet):")
            action_evs = [
                ("HIT", entry.ev_hit),
                ("STAND", entry.ev_stand),
                ("DOUBLE", entry.ev_double),
                ("SPLIT", entry.ev_split),
            ]
            ev_lines: List[str] = []
            for name, ev in action_evs:
                if ev is None:
                    continue
                markers = []
                if name == entry.optimal_action:
                    markers.append("optimal")
                if name == user_action:
                    markers.append("you")
                marker_str = f" [{' & '.join(markers)}]" if markers else ""
                line = f"  {name:<6}: {ev:+.3f}{marker_str}"
                print(line)
                ev_lines.append(line)

            # If the simulated EV-best action disagrees with the book by a
            # significant margin, surface that as an informational note.
            ev_note = ""
            valid_evs = {name: ev for name, ev in action_evs if ev is not None}
            if valid_evs and entry.optimal_action in valid_evs:
                best_action, best_ev = max(
                    valid_evs.items(), key=lambda kv: kv[1]
                )
                book_ev = valid_evs[entry.optimal_action]
                diff_from_book = best_ev - book_ev
                if (
                    best_action != entry.optimal_action
                    and abs(diff_from_book) >= EV_SIGNIFICANCE_THRESHOLD
                ):
                    ev_note = (
                        f"Note: simulated EV favors {best_action} "
                        f"over book {entry.optimal_action} "
                        f"by {diff_from_book:+.3f}."
                    )
                    print(ev_note)

            # Build a compact multi-line summary (including EV table) for display
            # before the next question.
            summary_lines: List[str] = []
            summary_lines.append(
                f"  {'Correct' if correct else 'Incorrect'} - "
                f"Player {format_cards(player_cards)} ({player_type} {player_value}) "
                f"vs Dealer {dealer_card} | "
                f"Optimal {entry.optimal_action}, You {user_action}"
            )
            if optimal_ev is not None:
                summary_lines.append(f"    Optimal EV {optimal_ev:+.3f}")
            if chosen_ev is not None and optimal_ev is not None:
                diff = optimal_ev - chosen_ev
                summary_lines.append(
                    f"    Your EV {chosen_ev:+.3f} (diff {diff:+.3f})"
                )
            if ev_lines:
                summary_lines.append("    EVs (per 1 unit base bet):")
                # ev_lines are already indented by two spaces; add two more for clarity
                summary_lines.extend(f"    {line}" for line in ev_lines)

            if ev_note:
                summary_lines.append(f"    {ev_note}")

            last_result_summary = "\n".join(summary_lines)

            print("\nSession stats:")
            for line in stats.summary_lines():
                print("  " + line)

            save_stats(stats_path, stats)
            print("---------------------------------------------------------")

    except KeyboardInterrupt:
        print("\nExiting trainer.")
        print("Final stats:")
        for line in stats.summary_lines():
            print("  " + line)
        save_stats(stats_path, stats)


if __name__ == "__main__":
    run_quiz()

