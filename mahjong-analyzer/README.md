# Mahjong Soul Batch Analyzer

A mobile-friendly, GitHub Actions based analysis pipeline for Mahjong Soul replay exports.

## What it does
- Accepts a ZIP/JSON/JSONL archive of replay data exported by the player.
- Normalizes the replay list and player starting hands.
- Calculates exact shanten with a standard four-player Riichi Mahjong hand calculator.
- Reports starting-hand structure: pairs, sequences/ryanmen/kanchan/penchan candidates, isolated tiles and tile distribution.
- Compares date ranges (for example 2026-12-13 vs 2026-12-14) without treating match results as evidence of starting-hand quality.

## Current limitation
This repository does **not** bypass Mahjong Soul login, CAPTCHA, rate limits, or private APIs. The official account authorization and replay acquisition need a user-controlled, supported export or browser session. Never put passwords, cookies, access tokens, or private replay links in source code or commit history.

## Run from a phone
1. Open this repository on GitHub.
2. Go to **Actions**.
3. Choose **Analyze uploaded replay data**.
4. Upload a ZIP, JSON, or JSONL replay export using the workflow's manual input (where supported) or add it under `input/` and commit it.
5. Download the `mahjong-analysis` artifact.

## Accepted normalized input
The first version supports a normalized JSON structure:

```json
{
  "games": [
    {
      "uuid": "optional-id",
      "start_time": "2026-12-14T09:26:00+08:00",
      "players": [
        {
          "account_id": 8475991,
          "seat": "west",
          "starting_hand": ["1m","2m","8m","8m","1p","2p","8p","9p","4s","9s","9s","E","S"]
        }
      ]
    }
  ]
}
```

If your replay export uses another schema, add a sample file with private identifiers removed and update the adapter. The analyzer intentionally flags unknown or incomplete records rather than inventing missing tiles.

## Output
- `games.csv`: one row per analyzed game.
- `daily_summary.csv`: date-level comparison.
- `report.md`: readable summary and data-quality warnings.

## Metrics
Exact shanten uses tile counts. Structural metrics are descriptive; wait/ukeire estimates require visible wall/dead-wall information and are not inferred from a starting hand alone. This avoids overstating precision.
