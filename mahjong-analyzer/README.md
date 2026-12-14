# Mahjong Soul Batch Analyzer

Mobile-friendly GitHub Actions pipeline for analyzing Mahjong Soul replay exports.

## What this project currently supports
- Import a ZIP containing JSON/JSONL files, or a single JSON/JSONL file.
- Analyze normalized records or decoded Mahjong Soul replay JSON. For decoded replays, the adapter extracts only the first hand of each match.
- Calculate standard / seven-pairs / thirteen-orphans shanten.
- Calculate theoretical improving tile copies (not live-wall ukeire).
- Compare daily starting-hand metrics and export CSV + Markdown reports.

## Important acquisition limitation
This project does not log in to Mahjong Soul, scrape private account data, bypass CAPTCHA, or evade rate limits. The Mahjong Soul record-list API requires an authenticated session/token. The Amae-Koromo public record endpoint has returned HTTP 429 in prior tests. We will only add an authenticated acquisition path if it can be done through a user-controlled, supported authorization flow. Never commit passwords, cookies, access tokens, or private account data.

## Input format (normalized JSON)
The first adapter expects this structure:
```json
{
  "games": [
    {
      "uuid": "optional-game-id",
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

Tile notation: `1m..9m` = characters, `1p..9p` = circles, `1s..9s` = bamboo, `E/S/W/N` = winds, `P/F/C` = dragons.

## Run from a phone
1. Open the repository on GitHub in your phone browser.
2. Add your replay export as `replays.zip` (or `replays.json`) under `mahjong-analyzer/input/` using **Add file → Upload files**.
3. Commit the upload. GitHub Actions starts automatically.
4. Open **Actions**, select the latest **Analyze uploaded replay data** run, and download the `mahjong-analysis` artifact.

## Optional automatic account retrieval

The workflow can fetch your recent four-player match replays directly from your own Mahjong Soul account when a valid session access token is stored as a GitHub Actions secret.

1. In the repository, open **Settings → Secrets and variables → Actions**.
2. Add a repository secret named `MAJSOUL_ACCESS_TOKEN` containing your own Mahjong Soul access token.
3. If your login provider requires a non-default OAuth type, add `MAJSOUL_OAUTH_TYPE` with the provider type number.
4. Open **Actions → Analyze uploaded replay data → Run workflow** and choose the account ID and number of days.

Do not paste the token into ChatGPT, issues, commit messages, source files, or workflow inputs. The workflow reads it from the encrypted secret, redacts it from errors, and does not save it in the output. The token-acquisition step depends on the account's login method; if you cannot obtain it safely on your phone, use a replay export instead. The exporter uses the upstream `SAPikachu/amae-koromo-scripts` WebSocket client pinned to a fixed commit and waits one second between replay-detail requests.

## Output
- `games.csv`: one row per match.
- `daily_summary.csv`: date-level comparison.
- `report.md`: readable summary and data-quality warnings.

## Metric interpretation
Starting-hand quality should be compared using shanten, improving tile copies, hand shape, seat, and a sufficiently large sample. Theoretical improving copies count tiles remaining in a four-copy set after subtracting the player's hand; they are not actual live-wall ukeire because discards, melds, and dead-wall information are not included. Match placement is not used as evidence of initial hand quality.
