#!/usr/bin/env python3
"""Analyze normalized Mahjong Soul starting hands. No login or network access."""
from __future__ import annotations
import argparse, csv, json, sys, zipfile
from pathlib import Path

SUITS = "mps"
HONORS = {"E": 27, "S": 28, "W": 29, "N": 30, "P": 31, "F": 32, "C": 33}
TILE_COUNT = 34

def tile_index(tile: str) -> int:
    tile = str(tile).strip()
    if tile in HONORS:
        return HONORS[tile]
    if len(tile) == 2 and tile[0] in "123456789" and tile[1] in SUITS:
        return SUITS.index(tile[1]) * 9 + int(tile[0]) - 1
    raise ValueError(f"Unsupported tile: {tile!r}")

def counts_from_hand(hand):
    if not isinstance(hand, list):
        raise ValueError("starting_hand must be a list")
    counts = [0] * TILE_COUNT
    for tile in hand:
        i = tile_index(tile)
        counts[i] += 1
        if counts[i] > 4:
            raise ValueError(f"More than four copies of tile {tile}")
    return counts

def shanten(counts):
    """Return minimum shanten for standard, chiitoitsu, or kokushi shapes."""
    best = 8
    def dfs(i, melds, taatsu, pair, c):
        nonlocal best
        while i < TILE_COUNT and c[i] == 0:
            i += 1
        if i == TILE_COUNT:
            best = min(best, 8 - 2 * melds - min(taatsu, 4 - melds) - pair)
            return
        # Leave one tile unused.
        c[i] -= 1
        dfs(i, melds, taatsu, pair, c)
        c[i] += 1
        # Triplet.
        if c[i] >= 3:
            c[i] -= 3
            dfs(i, melds + 1, taatsu, pair, c)
            c[i] += 3
        # Sequence.
        if i < 27 and i % 9 <= 6 and c[i + 1] and c[i + 2]:
            c[i] -= 1; c[i + 1] -= 1; c[i + 2] -= 1
            dfs(i, melds + 1, taatsu, pair, c)
            c[i] += 1; c[i + 1] += 1; c[i + 2] += 1
        # Head pair.
        if not pair and c[i] >= 2:
            c[i] -= 2
            dfs(i, melds, taatsu, 1, c)
            c[i] += 2
        # Incomplete groups.
        if taatsu < 4 and c[i] >= 2:
            c[i] -= 2
            dfs(i, melds, taatsu + 1, pair, c)
            c[i] += 2
        if taatsu < 4 and i < 27:
            if i % 9 <= 7 and c[i + 1]:
                c[i] -= 1; c[i + 1] -= 1
                dfs(i, melds, taatsu + 1, pair, c)
                c[i] += 1; c[i + 1] += 1
            if i % 9 <= 6 and c[i + 2]:
                c[i] -= 1; c[i + 2] -= 1
                dfs(i, melds, taatsu + 1, pair, c)
                c[i] += 1; c[i + 2] += 1
    dfs(0, 0, 0, 0, counts[:])
    pairs = sum(n >= 2 for n in counts)
    unique = sum(n > 0 for n in counts)
    best = min(best, 6 - pairs + max(0, 7 - unique))
    terminals = [0, 8, 9, 17, 18, 26, 27, 28, 29, 30, 31, 32, 33]
    distinct = sum(counts[i] > 0 for i in terminals)
    has_pair = any(counts[i] >= 2 for i in terminals)
    return min(best, 13 - distinct - int(has_pair))

def theoretical_ukeire(counts, current_shanten=None):
    """Copies in the four-copy tile set that improve shanten; not live-wall ukeire."""
    current = shanten(counts) if current_shanten is None else current_shanten
    improving = []
    total = 0
    for i, n in enumerate(counts):
        if n >= 4:
            continue
        trial = counts[:]
        trial[i] += 1
        if shanten(trial) < current:
            copies = 4 - n
            total += copies
            improving.append((tile_name(i), copies))
    return total, improving

def tile_name(i):
    if i < 27:
        return f"{i % 9 + 1}{SUITS[i // 9]}"
    return {27:"E",28:"S",29:"W",30:"N",31:"P",32:"F",33:"C"}[i]

def shape_metrics(counts):
    pairs = sum(n == 2 for n in counts)
    triplets = sum(n >= 3 for n in counts)
    isolated = 0
    for i, n in enumerate(counts):
        if n != 1:
            continue
        neighbors = []
        if i < 27:
            if i % 9 > 0: neighbors.append(i - 1)
            if i % 9 < 8: neighbors.append(i + 1)
            if i % 9 > 1: neighbors.append(i - 2)
            if i % 9 < 7: neighbors.append(i + 2)
        if not any(counts[j] for j in neighbors):
            isolated += 1
    return pairs, triplets, isolated

def parse_text(raw, source):
    if source.lower().endswith(".jsonl"):
        games = []
        for line in raw.splitlines():
            if line.strip():
                games.extend(extract_games(json.loads(line)))
        return games
    return extract_games(json.loads(raw))

def extract_games(obj):
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict) and isinstance(obj.get("games"), list):
        return obj["games"]
    if isinstance(obj, dict) and ("starting_hand" in obj or "startingHand" in obj):
        return [obj]
    raise ValueError("Unknown input schema; expected {games:[...]} or a game record.")

def load_records(path):
    if path.suffix.lower() == ".zip":
        games = []
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                if name.lower().endswith((".json", ".jsonl")):
                    games.extend(parse_text(archive.read(name).decode("utf-8-sig"), name))
        return games
    return parse_text(path.read_text(encoding="utf-8-sig"), str(path))

def analyze(input_path, account_id, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    rows, warnings = [], []
    for game in load_records(input_path):
        start = game.get("start_time") or game.get("startTime") or ""
        players = game.get("players", [])
        for player in players:
            pid = str(player.get("account_id", player.get("accountId", "")))
            if pid != str(account_id) and not (len(players) == 1 and not pid):
                continue
            hand = player.get("starting_hand") or player.get("startingHand")
            if not isinstance(hand, list) or len(hand) != 13:
                warnings.append(f"{game.get('uuid', 'unknown')}: expected a 13-tile starting hand")
                continue
            try:
                counts = counts_from_hand(hand)
                sh = shanten(counts)
                ukeire, tiles = theoretical_ukeire(counts, sh)
                pairs, triplets, isolated = shape_metrics(counts)
                rows.append({
                    "uuid": game.get("uuid", ""),
                    "start_time": start,
                    "date": str(start)[:10],
                    "seat": player.get("seat", player.get("seatWind", "")),
                    "starting_hand": " ".join(hand),
                    "shanten": sh,
                    "theoretical_improving_copies": ukeire,
                    "improving_tiles": ";".join(f"{t}:{n}" for t, n in tiles),
                    "pairs": pairs,
                    "triplets": triplets,
                    "isolated_tiles": isolated,
                })
            except Exception as exc:
                warnings.append(f"{game.get('uuid', 'unknown')}: {exc}")
    fields = ["uuid","start_time","date","seat","starting_hand","shanten",
              "theoretical_improving_copies","improving_tiles","pairs","triplets","isolated_tiles"]
    with (out_dir / "games.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    daily = {}
    for row in rows:
        daily.setdefault(row["date"], []).append(row)
    summary_fields = ["date","games","avg_shanten","avg_theoretical_improving_copies","avg_pairs","avg_isolated_tiles"]
    with (out_dir / "daily_summary.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=summary_fields); writer.writeheader()
        for date, group in sorted(daily.items()):
            n = len(group)
            writer.writerow({
                "date": date, "games": n,
                "avg_shanten": round(sum(x["shanten"] for x in group) / n, 3),
                "avg_theoretical_improving_copies": round(sum(x["theoretical_improving_copies"] for x in group) / n, 3),
                "avg_pairs": round(sum(x["pairs"] for x in group) / n, 3),
                "avg_isolated_tiles": round(sum(x["isolated_tiles"] for x in group) / n, 3),
            })
    report = ["# Mahjong starting-hand analysis", "", f"Analyzed hands: {len(rows)}",
              f"Data-quality warnings: {len(warnings)}", "",
              "Theoretical improving copies are calculated from the four-copy tile set after accounting for tiles in the player's hand. They are NOT live-wall ukeire because discards, melds, and dead-wall information are not included.",
              "Placements and final scores are deliberately excluded from starting-hand quality.", "", "## Daily summary", ""]
    for date, group in sorted(daily.items()):
        n = len(group)
        report.append(f"- {date}: {n} hands; mean shanten {sum(x['shanten'] for x in group)/n:.2f}; mean theoretical improving copies {sum(x['theoretical_improving_copies'] for x in group)/n:.2f}; mean isolated tiles {sum(x['isolated_tiles'] for x in group)/n:.2f}")
    report += ["", "## Data-quality warnings", ""] + (["- " + x for x in warnings] if warnings else ["- None"])
    (out_dir / "report.md").write_text("\n".join(report), encoding="utf-8")
    print(f"Analyzed {len(rows)} hands; {len(warnings)} warnings.")
    if not rows:
        sys.exit(2)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--account-id", default="8475991")
    parser.add_argument("--out", type=Path, default=Path("output"))
    args = parser.parse_args()
    analyze(args.input, args.account_id, args.out)

if __name__ == "__main__":
    main()
