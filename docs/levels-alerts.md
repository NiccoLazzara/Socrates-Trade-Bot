# Levels + alerts tool

`pine-scripts/socrates_levels_alerts_v1.pine` — an indicator, not a strategy. It places no trades.

**What it is for:** it marks the levels Socrates trades from and pings you when price turns at one while VIX (NQ/ES) or the dollar (gold) confirms. You look at the chart and decide.

**What it is not:** a signal to follow blindly. Taking every one of these signals mechanically lost money over 14 years in every version tested (see [backtest-results.md](backtest-results.md)).

## What you see on the chart

- **Dashed lines:** daily open, previous-day high/low, Monday high/low, weekly open, previous-week high/low.
- **Solid lines:** 4-hour lines drawn on candle bodies with at least 2 touches.
- **Triangles marked L or S:** a turn at a level that met the alert rules. Lime = A+, aqua = A, silver = B, grey = C.
- **Status table:** nearest level and distance, whether VIX/dollar is rising or falling, how many of the 5 big tech stocks are up or down, buy/sell volume share, and what the current bar is doing.

## Grades

| Grade | Means | Telegram |
|---|---|---|
| C | Turn at a level, VIX/dollar not confirming | Silent message (was stored only until 10 December) |
| B | + VIX/dollar turning the other way | Silent message |
| A | + one more (big tech agreeing, or volume on the trade side) | Message |
| A+ | + everything available | Message |

Gold has no big-tech check, so on gold B + volume = A+.

## Three kinds of message

| Message | When it fires | What it carries |
|---|---|---|
| **Heads-up** (setup H) | The moment price touches a level, during the candle. At most once per level per 6 bars. Sent silently. | Level and current price only. No entry, stop or target. |
| **Early wick** (setup W) | A candle touches the level and closes back off it with a wick at least half the candle long, whatever its colour. Fires at that candle's close. | Entry, stop, target, grade. |
| **Full turn** (setup F) | A whole candle closes in the trade's direction beyond the previous close, after a touch in the last 3 bars. | Entry, stop, target, grade. |

On the chart a small circle marked "w" is an early wick; a triangle is a full turn. Each kind has its own 6-bar cooldown, so an early wick can be followed by a full turn. Heads-ups and early wicks can be switched off in the indicator settings. Heads-ups are stored in `socrates.alerts` with `setup_type = 'H'` and a placeholder grade of B; exclude them when counting trades.

Early wick and heads-up were added on 9 December 2026 and have no live track record. The review tool includes early-wick setups (Signal filter) so they can be judged on past data.

## Setup

1. Open a 5-minute chart of NQ1!, MNQ1!, ES1!, GC1! or MGC1!.
2. Pine Editor → paste the file → Save → Add to chart.
3. Create an alert: Condition = `SLA_v1`, then "Any alert() function call" at the top of the operator dropdown below it. Notifications → Webhook URL = the n8n address with `?token=` and the secret (see [n8n-setup.md](n8n-setup.md)). Leave the message box as it is.
4. Repeat step 3 on each chart you want alerts from.

The payload uses schema 1.0 with `setup_type` "F", so the existing n8n workflow, Supabase table and Telegram format take it with no changes. The stop and targets in the message are reference points (just past the level and wick; the next two levels), not instructions.

## Settings worth knowing

- **Lowest grade to send** (default C). Set to B to stop logging unconfirmed turns.
- **Alert hours** (default 9:30–12:00 ET, his trading window).
- **Bars between alerts in the same direction** (default 6 = 30 minutes on a 5-minute chart).
- **Status table position** if it overlaps another indicator.

## Status (9 December 2026)

- Alert hours on the live alerts are set to "All hours" (the script default is still 9:30-12:00 ET).
- A confirmation only counts while that market is trading. Overnight the stock market is closed, so the best Nasdaq grade is A (VIX + volume); while VIX is closed too, every alert is a C. Before this fix, stale closing values were being counted overnight.
- First real alert fired and reached Telegram on 9 December at 14:55 ET.

- Alerts are live on NQ1! and GC1!, 5-minute. They expire 8 January 2027 and need renewing then.
- A test payload went through n8n, Supabase and Telegram successfully.
- Not yet seen: a real alert firing from TradingView on its own.
- Running it alongside the Confluence Alert Engine on the same chart sends both sets of alerts. The engine has no alert set up at present.

## Trade review tool

`python review/build_review.py` downloads ~60 days of 5-minute data from Yahoo Finance, re-creates these rules in Python, and writes `review/review.html`. Open that file in a browser. Each setup is shown up to the alert bar only; you choose Take / Skip / Unsure with reasons, then play it forward bar by bar. The Results tab scores your decisions and reasons. Half of all setups are held back (see `review/data/setups_all.csv`, column `set`) so rules from the review can be tested on unseen trades. Yahoo data differs slightly from TradingView, so setups are close to, not identical with, live alerts.

## How the 4-hour lines are built

- **4-hour lines (blue).** Turning points of 4-hour candle bodies are grouped
  when they sit within a quarter of the average 4-hour range. A group with three
  or more turns becomes a line. The lines are built inside the 4-hour
  timeframe, so they use months of history even on a 5-minute chart. A line is
  forgotten once price has not turned at it for 1600 four-hour bars (about a year).
- **1-hour lines (purple).** Same rule on 1-hour candles, three or more turns,
  forgotten after 345 one-hour bars (about three weeks). They are drawn only.
  They do not trigger alerts unless "1H lines can trigger alerts" is switched
  on in the settings.
