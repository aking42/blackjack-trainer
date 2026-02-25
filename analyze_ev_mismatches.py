import json
from typing import Dict, List, Tuple


def main() -> None:
    with open("strategy_with_ev.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    mismatches: List[
        Tuple[str, int, int, str, str, Dict[str, float]]
    ] = []

    for e in data:
        pt = e["player_type"]
        pv = int(e["player_value"])
        du = int(e["dealer_upcard"])
        opt = e["optimal_action"]
        evs = {
            "HIT": e.get("ev_hit"),
            "STAND": e.get("ev_stand"),
            "DOUBLE": e.get("ev_double"),
            "SPLIT": e.get("ev_split"),
        }
        valid = {a: v for a, v in evs.items() if v is not None}
        if not valid:
            continue
        best_action = max(valid.items(), key=lambda kv: kv[1])[0]
        if best_action != opt:
            mismatches.append((pt, pv, du, opt, best_action, valid))

    print(f"Total entries: {len(data)}")
    print(f"Mismatches (book vs EV-best): {len(mismatches)}")
    print()

    by_type = {}
    for pt, *_ in mismatches:
        by_type[pt] = by_type.get(pt, 0) + 1
    print("Mismatches by player_type:")
    for pt, count in sorted(by_type.items()):
        print(f"  {pt}: {count}")

    print()
    print("First 40 mismatches:")
    for pt, pv, du, opt, best, valid in mismatches[:40]:
        ev_str = ", ".join(f"{a}={v:+.3f}" for a, v in sorted(valid.items()))
        print(f"{pt:5} {pv:2} vs {du}: book={opt}, ev-best={best} | {ev_str}")


if __name__ == "__main__":
    main()

