#!/usr/bin/env python3
"""Analyze normalized Mahjong Soul replay data; never attempts authentication."""
from __future__ import annotations
import argparse, csv, json, sys, zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path

SUITS = "mps"
HONORS = {"E": 31, "S": 32, "W": 33, "N": 34, "P": 35, "F": 36, "C": 37}

def tile_index(tile: str) -> int:
    tile = str(tile).strip()
    if tile in HONORS:
        return HONORS[tile]
    if len(tile) == 2 and tile[0] in "123456789" and tile[1] in SUITS:
        return SUITS.index(tile[1]) * 9 + int(tile[0])
    raise ValueError(f"Unsupported tile: {tile!r}")

def counts_from_hand(hand):
    counts = [0] * 38
    for t in hand:
        i = tile_index(t)
        counts[i] += 1
        if counts[i] > 4:
            raise ValueError(f"More than four copies of tile {t}")
    return counts

def standard_shanten(counts):
    """Exact minimum shanten over standard, seven-pairs and thirteen-orphans forms."""
    best = 8
    # Standard form: DFS over melds, taatsu, and pair.
    def dfs(i, melds, taatsu, pair, c):
        nonlocal best
        while i < 34 and c[i] == 0:
            i += 1
        if i >= 34:
            t = min(taatsu, 4 - melds)
            best = min(best, 8 - 2 * melds - t - pair)
            return
        if 8 - 2 * melds - min(taatsu,4-melds) - pair >= best:
            # still explore only if no better bound can be established
            pass
        # Skip one tile
        c[i] -= 1; dfs(i, melds, taatsu, pair, c); c[i] += 1
        # Triplet
        if c[i] >= 3:
            c[i] -= 3; dfs(i, melds+1, taatsu, pair, c); c[i] += 3
        # Sequence within suited suits
        if i < 27 and i % 9 <= 6 and c[i+1] and c[i+2]:
            c[i]-=1; c[i+1]-=1; c[i+2]-=1
            dfs(i, melds+1, taatsu, pair, c)
            c[i]+=1; c[i+1]+=1; c[i+2]+=1
        if not pair and c[i] >= 2:
            c[i]-=2; dfs(i, melds, taatsu, 1, c); c[i]+=2
        if taatsu < 4 and c[i] >= 2:
            c[i]-=2; dfs(i, melds, taatsu+1, pair, c); c[i]+=2
        if taatsu < 4 and i < 27:
            # adjacent or one-gap incomplete sequences
            if i % 9 <= 7 and c[i+1]:
                c[i]-=1; c[i+1]-=1
                dfs(i, melds, taatsu+1, pair, c)
                c[i]+=1; c[i+1]+=1
            if i % 9 <= 6 and c[i+2]:
                c[i]-=1; c[i+2]-=1
                dfs(i, melds, taatsu+1, pair, c)
                c[i]+=1; c[i+2]+=1
    dfs(0,0,0,0,counts[:])
    # Chiitoitsu
    pairs = sum(1 for x in counts[:34] if x >= 2)
    unique = sum(1 for x in counts[:34] if x)
    chiitoi = 6 - pairs + max(0, 7-unique)
    best = min(best, chiitoi)
    # Kokushi
    terminals = [0,8,9,17,18,26,27,28,29,30,31,32,33]
    distinct = sum(1 for i in terminals if counts[i])
    has_pair = any(counts[i] >= 2 for i in terminals)
    best = min(best, 13-distinct-int(has_pair))
    return best

def suit_label(i):
    if i < 9: return f"{i+1}m"
    if i < 18: return f"{i-8}p"
    if i < 27: return f"{i-17}s"
    return {27:"E",28:"S",29:"W",30:"N",31:"P",32:"F",33:"C"}[i]

def shape_metrics(counts):
    pairs = sum(1 for x in counts[:34] if x == 2)
    triplets = sum(1 for x in counts[:34] if x >= 3)
    isolated = 0
    candidate_taatsu = 0
    for i in range(34):
        if counts[i] == 0: continue
        if counts[i] == 1:
            neighbors = []
            if i < 27:
                if i % 9 > 0: neighbors.append(i-1)
                if i % 9 < 8: neighbors.append(i+1)
                if i % 9 > 1: neighbors.append(i-2)
                if i % 9 < 7: neighbors.append(i+2)
            if not any(counts[j] for j in neighbors):
                isolated += 1
        if counts[i] >= 2:
            candidate_taatsu += 1
    return pairs, triplets, isolated, candidate_taatsu

def load_records(path: Path):
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            records=[]
            for name in z.namelist():
                if name.lower().endswith((".json",".jsonl")):
                    raw=z.read(name).decode("utf-8-sig")
                    records.extend(parse_text(raw, name))
            return records
    return parse_text(path.read_text(encoding="utf-8-sig"), str(path))

def parse_text(raw, source):
    if source.lower().endswith(".jsonl"):
        result=[]
        for line in raw.splitlines():
            if line.strip(): result.extend(extract_games(json.loads(line)))
        return result
    return extract_games(json.loads(raw))

def extract_games(obj):
    if isinstance(obj,list): return obj
    if isinstance(obj,dict):
        if isinstance(obj.get("games"),list): return obj["games"]
        if "starting_hand" in obj: return [obj]
    raise ValueError("Unknown schema. Expected {games:[...]} or a game record.")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("input",type=Path)
    ap.add_argument("--account-id",default="8475991")
    ap.add_argument("--out",type=Path,default=Path("output"))
    args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    rows=[]; warnings=[]
    for game in load_records(args.input):
        start=game.get("start_time") or game.get("startTime") or ""
        players=game.get("players",[])
        selected=[]
        for p in players:
            pid=str(p.get("account_id",p.get("accountId","")))
            if pid == str(args.account_id) or (len(players)==1 and not pid):
                selected.append(p)
        for p in selected:
            hand=p.get("starting_hand") or p.get("startingHand")
            if not isinstance(hand,list) or len(hand)!=13:
                warnings.append(f"{game.get('uuid','unknown')}: missing or non-13-tile hand")
                continue
            try:
                c=counts_from_hand(hand)
                pairs,trips,isolated,taatsu=shape_metrics(c)
                rows.append({
                    "uuid":game.get("uuid",""),"start_time":start,"date":str(start)[:10],
                    "seat":p.get("seat",p.get("seatWind","")),
                    "starting_hand":" ".join(hand),"shanten":standard_shanten(c),
                    "pairs":pairs,"triplets":trips,"isolated_tiles":isolated,
                    "pair_or_triplet_groups":taatsu
                })
            except Exception as e:
                warnings.append(f"{game.get('uuid','unknown')}: {e}")
    fields=["uuid","start_time","date","seat","starting_hand","shanten","pairs","triplets","isolated_tiles","pair_or_triplet_groups"]
    with (args.out/"games.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
    daily={}
    for r in rows: daily.setdefault(r["date"],[]).append(r)
    with (args.out/"daily_summary.csv").open("w",newline="",encoding="utf-8-sig") as f:
        cols=["date","games","avg_shanten","avg_pairs","avg_isolated_tiles"]
        w=csv.DictWriter(f,fieldnames=cols); w.writeheader()
        for date,rs in sorted(daily.items()):
            n=len(rs); w.writerow({"date":date,"games":n,"avg_shanten":round(sum(x["shanten"] for x in rs)/n,3),"avg_pairs":round(sum(x["pairs"] for x in rs)/n,3),"avg_isolated_tiles":round(sum(x["isolated_tiles"] for x in rs)/n,3)})
    lines=["# Mahjong starting-hand analysis","",f"Analyzed games: {len(rows)}",f"Warnings: {len(warnings)}","",
           "The score/placement is deliberately excluded from starting-hand quality.","",
           "## Daily summary",""]
    for date,rs in sorted(daily.items()):
        lines.append(f"- {date}: {len(rs)} games, mean shanten {sum(x['shanten'] for x in rs)/len(rs):.2f}, mean pairs {sum(x['pairs'] for x in rs)/len(rs):.2f}, mean isolated tiles {sum(x['isolated_tiles'] for x in rs)/len(rs):.2f}")
    lines += ["","## Data quality warnings",""] + (["- "+x for x in warnings] if warnings else ["- None"])
    (args.out/"report.md").write_text("\n".join(lines),encoding="utf-8")
    print(f"Analyzed {len(rows)} player hands; {len(warnings)} warnings.")
    if not rows: sys.exit(2)
if __name__=="__main__": main()
