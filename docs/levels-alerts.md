# Levels + alerts tool

`pine-scripts/socrates_levels_alerts_v1.pine` — an indicator, not a strategy. It places no trades.

**What it is for:** it marks the levels Socrates trades from and pings you when price turns at one while VIX (NQ/ES) or the dollar (gold) confirms. You look at the chart and decide.

**What it is not:** a signal to follow blindly. Taking every one of these signals mechanically lost money over 14 years in every version tested (see [backtest-results.md](backtest-results.md)).

## What you see on the chart

- **Dashed lines:** daily open, previous-day high/low, Monday high/low, weekly open, previous-week high/low.
- **Solid red lines:** daily pivot lines. **Solid blue lines:** 4-hour pivot lines. Both are drawn on candle bodies and need at least 2 touches (see below).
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
| **Early** (setup E) | During the candle, as soon as price has touched a level and pulled back 0.05 of the hourly range off it (about 6 points on Nasdaq). At most once per level per 6 bars. Sent silently. Replaced the heads-up on 12 December 2026. | Entry (price now), stop just past the touch, next level as target. Not graded. |
| **Early wick** (setup W) | A candle touches the level and closes back off it with a wick at least half the candle long, whatever its colour. Fires at that candle's close. | Entry, stop, target, grade. |
| **Full turn** (setup F) | A whole candle closes in the trade's direction beyond the previous close, after a touch in the last 3 bars. | Entry, stop, target, grade. |

On the chart a small circle marked "w" is an early wick; a triangle is a full turn. Each kind has its own 6-bar cooldown, so an early wick can be followed by a full turn. Heads-ups and early wicks can be switched off in the indicator settings. Heads-ups are stored in `socrates.alerts` with `setup_type = 'H'` and a placeholder grade of B; exclude them when counting trades.

Early wick and heads-up were added on 9 December 2026 and have no live track record. The review tool includes early-wick setups (Signal filter) so they can be judged on past data.

### "At a level" means near it, and late alerts are held back (11 December 2026)

- **Touch zone.** A level counts as reached when price comes within 10% of the average hourly range of it (about 13 points on Nasdaq). Price does not have to hit the line. A test on 60 days found that requiring an exact touch gave fewer alerts and no better results, so the zone was kept.
- **Touched or near miss.** Every message now has a Level line that says `touched` or `near miss, X pts short`, and how many points off the level the alert fired. Heads-ups say "near" with the gap when price has not reached the line yet.
- **Lateness cap.** An entry alert is held back when the candle closes more than 0.27 of the hourly range past the level (about 35 points on Nasdaq). In the 60-day test the latest third of alerts lost money in both halves of the data. Setting: "Hold back alerts further than this past the level"; 0 switches it off. The review tool applies the same cap (`LATE_K`).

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

## Pivot lines, his way (12 December 2026)

From his short video "Pivot to pivot" (he marks lines on the daily or 4-hour chart, starts at the left, keeps lines on candle bodies, looks right to confirm more than one touch, and sets the line at the middle of the touches).

1. **Start left.** Turning points are taken oldest first. A turning point is the highest or lowest candle BODY among 3 daily candles (8 four-hour candles) on each side.
2. **Look right.** Any later, smaller body turn (2 candles each side) within the merge distance of that line is another touch, and moves the line to the average of its touches.
3. **Wicks only when needed.** A wick turn counts as a touch only where no body reached the line, and only matters when the bodies alone give fewer than 2 touches. Wicks never move the line.
4. **A line needs at least 2 touches.** One-touch lines are no longer drawn.
5. **Daily lines:** up to 8, about a year of history, merge distance 0.15 x daily ATR. **4-hour lines:** up to 20, as before; a 4-hour line within 0.45% of price of a daily line is dropped as a duplicate.

60-day Nasdaq test (same alert rules, lateness cap on): old lines 13.2 alerts a day, +0.12R; 4-hour lines needing 2 touches 12.6 a day, +0.20R; adding daily lines 12.5 a day, +0.11R. All within the margin of error (about 0.19R), so this change is for matching his method, not a proven improvement.

## How the 4-hour lines are built

Changed 10 December 2026 to cut the chart from about 33 four-hour lines to the few that matter. Tuned against 13 lines drawn by hand on the MNQ 4-hour chart; the rule lands within 75 points of 12 of them.

1. **Only big swings count.** A turning point is the highest or lowest candle body among 8 four-hour candles on each side.
2. **Each turn is weighted by the move away from it.** The weight is how far price travelled from the turn, on both sides, before coming back through it (the smaller side, in ATRs).
3. **Turns within 0.25 x ATR form one line.** A line's score is the sum of its turns' weights.
4. **The 20 strongest lines are kept**, strongest first, skipping any line within 0.9% of price of a stronger one.
5. **Turning points older than 1500 four-hour bars (about a year) are forgotten.**

The lines are built inside the 4-hour timeframe. On a 5-minute chart TradingView only supplies 4-hour history back to 1 January 2026 when measured on 10 December 2026 (1,459 bars; the 1-hour and 4-hour charts get it back to 2019), which is why the memory is capped at about a year: every chart timeframe then sees roughly the same lines.

The 1-hour lines were removed. Signals at them lost about 0.15R per trade in the 60-day test.

60-day review-tool results with this rule (10 December 2026): Nasdaq signals at 4-hour lines, full turns -0.02R on 234, early wicks +0.03R on 76. Gold: full turns +0.27R on 133, early wicks +0.56R on 47.
