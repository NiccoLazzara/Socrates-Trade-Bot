# Backtesting the Socrates engine

`pine-scripts/socrates_confluence_backtest_v1.pine` is a TradingView **strategy** version of the Lite alert engine. Its signal logic is a straight copy of the Lite file, so each simulated trade is an alert the live engine would have sent. TradingView's Strategy Tester then reports win rate, profit factor and drawdown, and a table on the chart breaks the results down by grade and setup.

It sends no alerts. Don't connect it to n8n.

## Running it

1. Open a **5-minute** chart of `NQ1!`, `MNQ1!`, `ES1!`, `MES1!`, `GC1!` or `MGC1!`.
2. Pine Editor → paste the whole file → **Add to chart**.
3. Open the **Strategy Tester** tab under the chart for the overall numbers (Overview, Performance Summary, List of Trades).
4. Read the **Backtest by grade** table in the bottom-right corner of the chart for the per-grade numbers.

### How much history you get

The test only covers the bars TradingView has loaded. On a 5-minute futures chart, 10,000 bars is roughly 6–7 weeks and 20,000 roughly 3 months, depending on your plan. For a longer test, turn on **Deep Backtesting** in the Strategy Tester (Premium plan and up) and set a date range.

For a sample worth trusting, aim for **at least 30 trades per grade** you care about. If a grade has fewer, treat its win rate as noise.

## The trade model

| Rule | Default | Input group |
|------|---------|-------------|
| Entry | Market order at the open of the bar after the signal | — |
| Stop | The engine's structural stop (spec §5) | — |
| Exit | Target 1 (spec §6). Options: Target 2, or half at T1 and half at T2 with the runner's stop moved to breakeven | Backtest — Trade Model |
| Size | 1 contract (doubled in the half/half mode) | Backtest — Trade Model |
| Costs | $2.25 commission per contract per side, 1 tick slippage per fill | strategy **Properties** tab |
| Overlap | One trade at a time; signals during a trade are skipped | — |
| Hours | New entries only 9:30 ET to the flat time; everything closed at 15:55 ET | Backtest — Trade Model |
| News | Skips 8:25–8:45, 9:55–10:15 and 13:55–14:15 ET every day | Backtest — Trade Model |
| No target found | Skip the trade (or use a fixed R multiple) | Backtest — Trade Model |
| Min R:R | Off (the playbook's 1.5 can be switched on) | Backtest — Trade Model |
| Grades | All four (A+, A, B, C) | Backtest — Grades to trade |

For micro contracts (MNQ, MES, MGC), lower the commission in the Properties tab to about $0.62.

## Reading the table

| Column | Meaning |
|--------|---------|
| Trades | Completed trades in the group. A half/half trade counts once. |
| Win % | Share of trades with a net P/L above zero (after costs). |
| Avg R | Average P/L ÷ planned risk. Planned risk is the distance from the signal bar's close to the stop. +0.3 means the group made 0.3× its risk per trade on average. |
| PF | Profit factor: gross wins ÷ gross losses. Above 1.0 makes money. |
| Net $ | Net P/L for the group. |

The bottom row counts signals that fired but weren't traded, and why. A large "in a trade" count means many signals overlap, so the results depend on which one came first.

**Win % alone doesn't tell you if it works.** A 40% win rate with 2R winners makes money, and a 70% win rate with 0.3R winners can lose. Look at Avg R and PF next to it.

## What the backtest can't show

- **News days.** Live, n8n checks the real release calendar. The backtest blocks the same fixed times every day, which is stricter than live on quiet days and misses releases at other times. Fed days aren't modelled.
- **Higher-timeframe data.** Daily, 4H and 1H values only update once their bar closes on past data. Live, they can update mid-bar, so live signals can differ a little from the backtest.
- **Fill quality.** Stops and targets fill at their exact price plus 1 tick of slippage. Fast markets can be worse.
- **Setup D** isn't built yet, so it's not tested.
- **SPY/NVDA/QQQ correlations** aren't used (this is built on the Lite file). Some NQ/ES signals grade one band lower than in the Full version.
- **Your discretion.** The trader can pass on alerts or manage them by hand. The backtest takes every signal mechanically.

## Keeping it in sync

Sections 0–15 are copied from `socrates_confluence_alert_engine_v1_lite.pine`. When the rules change in the Lite file, copy the same change here or the backtest will be testing old rules.
