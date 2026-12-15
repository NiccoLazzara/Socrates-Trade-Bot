# Socrates trade bot — working notes for Claude

Read this first. It is the handoff between computers and sessions. Last updated 15 December 2026.

## Who you are working with

- The owner is not technical. Be very straight to the point, plain language, step by step.
- They trade MNQ (micro Nasdaq futures) by hand from Telegram alerts. They want to auto-trade eventually.
- Never place trades, enter passwords or keys, or sign in for them. No personal investment advice.
- Never print the n8n webhook secret (the `?token=` value). Hide tokens when showing workflow JSON.
- After any change (indicator, n8n, docs, review tool), update this file to match and commit + push to GitHub. The owner asked for this standing rule: GitHub is the handoff between computers.
- Work from one computer at a time so the copies don't drift. From 13 December 2026, all work happens from the laptop. Run `git pull` before starting.

## What this is

A decision-support tool that copies how the trader "Socrates Investments" trades: turns at marked levels.

    TradingView indicator -> TradingView alert (webhook) -> n8n -> Supabase -> Telegram

| Piece | Where |
|---|---|
| Indicator | `pine-scripts/socrates_levels_alerts_v1.pine`. On TradingView it is "Socrates Levels + Alerts v1.0", short name `SLA_v1`, under Indicators > Personal. Currently version 20 (same code as v17; the live alert is on v17). Three older "Socrates Confluence Alert Engine" scripts from May 2026 are also saved; ignore them. |
| Live alert | TradingView alert on NQ1! 5-minute, condition `SLA_v1` + "Any alert() function call", all hours. Expires 8 January 2027 and must be renewed. |
| n8n | Workflow "Socrates Alert Receiver v1" (id `OUvvB4vRI3Gl2Nec`). Repo copy: `n8n-workflows/socrates-alert-receiver.v1.json`. |
| Database | Supabase project `yrjxafiqsydkkpehyzec`, table `socrates.alerts`. |
| Review tool | `python review/build_review.py --cached` writes `review/review.html` (blind trade review, 60 days of Yahoo data). Mirrors the indicator's rules in Python, so change both together. |
| Docs | `docs/levels-alerts.md` is the main one. Transcripts of his videos are in `docs/transcripts`. |

**Chart layouts (set up 13 Dec 2026), both named "Unnamed":**
- `chart/pD4pLZio`: 5 stacked charts (TSLA 1m, NVDA, GOOGL, AAPL, VIX, all 5m), solid black background. Only "Key Levels SpacemanBTC IDWM" is **shown**. Every other indicator is kept but **hidden** (eye icon), per the owner: Santis, VWAP AA, PO3, LuxAlgo S&D, Key Levels, ICT Killzones, EMAs, VWAP, and old `SLA_v1` copies (NVDA's is still v5).
- `chart/NhupSCa8`: MNQ1! 5m, the chart the owner trades from. Dark theme, "Scale price chart only" on (otherwise far-away level lines squash the candles). Shown: `SLA_v1` (latest), Spaceman's Key Levels, Volume. Hidden: Santis, VWAP AA, PO3, LuxAlgo S&D, Key Levels.
- Indicator template "Socrates full set" (from the TSLA chart) holds that whole set with settings. Applying it replaces a chart's indicators. Re-add `SLA_v1` fresh from the Pine Editor afterwards, because the template's copy is pinned to v17.
- The live alert runs on NQ1! on TradingView's servers, whatever the charts show.

**Socrates vs Spaceman key levels:** `SLA_v1` draws the 8 key levels as thin aqua dashed lines, labelled 8 bars right of the last candle. Spaceman draws the same levels at the same prices in thicker lines, on top, so Socrates' copies are hard to see. On 13 Dec I tried thick solid pink lines (v18/v19). The owner couldn't read the labels (the line ran through the text), so it was reverted: **v20 is byte-identical to v17**, and the repo matches. If this comes up again, keep the labels readable (e.g. a thin line, labels off the line).

**Checking the pipeline:** the n8n MCP can't read this workflow (MCP access is off for it). Query `socrates.alerts` instead: `delivered_to_telegram` and `telegram_message_id` show the Telegram send.

## How to change things

- **Indicator:** edit the `.pine` file, copy it to the clipboard, then in Chrome: Pine Editor > make sure "Socrates Levels + Alerts v1.0" is the open script > click the code > Ctrl+A, Ctrl+V, Ctrl+S > check the console says "saved". Do not overwrite the owner's other saved scripts.
- **Alerts keep the version they were saved with.** After saving the script: Alerts panel > hover the `SLA_v1` row > gear > Condition dropdown > pick the newest `SLA_v1 ... vN` > Save. Check the row says Active.
- **n8n:** the n8n connector cannot edit this workflow. Use Chrome: open the workflow, double-click the node, click the code, Ctrl+A, Ctrl+V, close the node, Publish, name the version, Publish.
- **Pine gotchas:** v5; `and` does not short-circuit; `ta.*` calls must sit at the top level of a function.

## How the indicator works now

- **Levels:** 8 key levels (daily open, previous-day high/low, Monday high/low, weekly open, previous-week high/low) plus daily and 4-hour pivot lines.
- **Pivot lines** follow his "Pivot to pivot" video: start left, candle-body turning points, later turns at the same price count as touches, a line needs 2 touches, wicks count only when bodies are not enough.
- **Alerts:** E = early (during the candle, price touched a level and pulled back; silent, not graded). W = wick rejection at candle close. F = full turn at candle close. W and F are graded C/B/A/A+ by VIX, big tech and volume.
- **Touch zone** is 0.10 x 1-hour ATR (about 13 points on Nasdaq). Entry alerts are held back when the close is more than 0.27 x 1-hour ATR past the level. Each message says "touched" or "near miss".
- **Telegram:** C, B and early alerts arrive silently; A and A+ make a sound. Dollar figures are per MNQ contract.

## What the testing has shown (60 days of Nasdaq, 5-minute)

Be honest with the owner about this. Nothing here is proven.

- Taking every signal is roughly break-even: about +0.1R per trade, margin of error about 0.2R.
- Fake (shifted) levels did as well as the real ones, so the levels alone show no edge.
- Grades are inverted in the data: C did better than A and A+.
- The latest third of alerts lost money, which is why the lateness cap exists.
- Requiring an exact touch of the line was consistently worse than allowing near misses.
- Earlier entries (limit at the level, 1-minute triggers) tested at break-even or worse.
- VIX turning at its own level looked good on 60 days (+0.36R) and failed on 2 years of hourly data.
- Session and 4H levels (tested 14 Dec 2026, NQ 60 days): Asia/London/New York open-high-low plus 4H open and previous 4H high/low. Adding them took alerts from 666 to 1,617 and the average fell from +0.10R to +0.02R. Alerts at the new levels averaged +0.04R (margin 0.08); the same levels moved 0.3-0.6% did as well. No edge, so they are not in the indicator. Turn on with `EXTRA_LEVELS = {"session", "4h"}` in `review/build_review.py` to re-test.
- His VIX trigger (VIX breaks its previous 4H low/high, comes back and is rejected; trade NQ the other way), 60 days 5m, 1R target: +0.03R on 78 trades (margin 0.22). Random entries: -0.01R. Fake VIX levels (moved 1-2%) did the same or better. Morning-only looked better (+0.14R) on only 21 trades, which is noise. No edge on its own. Scripts: `review/tests/`.
- The owner's own picks did well: 31 "Take" trades averaged +0.94R, "Unsure" lost. Their judgment is the edge so far.

## Open items

- The early alert is proven live: an E alert (grade B short, 26,456) fired at the 13 December 18:00 ET open and reached Telegram. The new lines and the touched/near-miss message are not yet confirmed by eye.
- The owner's 89 review answers are in `review/answers/review_answers_2026-12-11.json`. The review page itself keeps answers in the browser, so they do not load into it automatically.
- Offered, not approved: a VIX-at-its-own-level check in the live indicator; rotating the webhook secret (it appeared in a screenshot); changing the `n8n_socrates` database password (it was pasted in chat).
- Gold alerts are paused.
- **His session/4H level labels** ("Asia High", "London Open", "4H Open", "Prev 4H Low"...) come from Spaceman's Key Levels ("SpacemanBTC Key Level V13.1") with its 4H and FX Sessions options switched on. On 14 Dec these were switched on in the owner's MNQ layout `chart/fmCHiTlG` (named "Santis ES 5m", shows MNQ1! 5m with Spaceman, `SLA_v1`, Volume): 4H Open, 4H Prev H/L, Daily Prev H/L, London / New York / Asia Range. On 15 Dec it was set to mirror his live chart (his settings line: Standard 30 250 Medium Small Solid 0300-1200 0800-1700 2000-0500): session times London 0300-1200, New York 0800-1700, Tokyo 2000-0500 (the defaults 0800-1600 / 1400-2100 / 0000-0900 gave different session highs/lows), and Monday range and Weekly levels switched off, as on his chart. His session lines are blue; ours are still white. Note `chart/NhupSCa8` returned "Can't open this chart layout" on 14 Dec. His Short wZ9wBPM3dto: he traded NQ off the **VIX** breaking and retesting its previous 4H low. Live stream HZurTBZU_9E (1 Dec 2026): main levels are hand-drawn daily pivots, entries confirmed by NVDA/AAPL and the VIX, plus the 10:00 ET shift (first 4H close after the US open). Tested 14 Dec: see the VIX previous-4H line under testing.
- **Monday levels lag a day (found 13 Dec):** `f_monday()` takes `[1]`, so during Monday's own session (from Sunday 18:00 ET) `SLA_v1` still shows *last* week's Monday high/low. Spaceman shows this Monday's range as it forms. Example: Sunday night 13 Dec, SLA monday low = 26,374.75 (Mon 7 Dec low, checked against Yahoo), while Spaceman showed about 26,330-26,345. From Tuesday on, both agree. This affects alerts during Mondays too. Fix offered to the owner: on Mondays, use the forming range or skip Monday levels. If changed, update `review/build_review.py` to match and move the live alert to the new version.
- The owner looked at the paid "Bman Studios" indicator. It is invite-only, so its code cannot be read. Its three ideas (Lorentzian direction filter, breaker blocks, auto entry/stop/targets) could be rebuilt and tested here.
- Long-term goal: auto-trading. Not started. Topstep allows API bots; Apex is unclear.
