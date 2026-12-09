# Backtest results log

What has been tested so far and what it showed. Newest findings first. All runs: TradingView Strategy Tester, 5-minute chart, 1 contract, $2.25 commission per side, 1 tick slippage. Run date: 9 December 2026.

**Bottom line:** no mechanical version tested so far has an edge. The scalp versions win about 71–80% of the time and still lose money over 14 years, because an average loss is more than twice an average win. Flipping the payoff (small losses, large wins) also loses. The entry itself has no measurable edge.

## How to judge a result

- **Use the 14-year run, not the chart window.** Strategy Tester → date range → "Entire history" turns on Deep Backtesting. The default chart window is only about 3.5 months of 5-minute bars, which is too few trades to trust.
- **Win rate alone means nothing.** With wins of about $450 and losses of about $1,030, break-even is a 70% win rate.
- **Deep Backtesting results only show in the Strategy report tab.** The on-chart tables still show the short chart window.

## 1. Fade method — `socrates_fade_method_backtest_v1.pine`

Built from his live-trading streams (see `docs/transcripts/youtube_auto_captions/`): price turns at a daily/weekly level or 4H body line on the 5-minute, VIX (NQ) or the dollar (gold) turning the other way, quick scalp exit, 9:30–12:00 ET, max 4 trades a day.

### 14 years (2012 – Dec 2026), Deep Backtesting

| Market | Version | Trades | Win % | Profit factor | Net $ | Max drawdown |
|---|---|---|---|---|---|---|
| NQ1! | Default | 4,199 | 71.6% | 0.89 | -51,170 | -63,378 |
| GC1! | Default | 4,007 | 71.1% | 0.89 | -39,001 | -57,638 |
| NQ1! | Stop "Beyond the level" | 4,085 | 80.0% | 0.89 | -58,268 | -70,827 |
| GC1! | Stop "Beyond the level" | 3,934 | 73.9% | 0.88 | -44,033 | -53,832 |
| NQ1! | Flipped payoff (see below) | 3,371 | 32.6% | 0.96 | -57,837 | -135,669 |
| GC1! | Flipped payoff (see below) | 3,390 | 34.1% | 0.95 | -38,797 | -77,814 |

**Flipped payoff** = stop "Tight at the level", target "Next level" at least 1.5x risk away, no time limit. It wins about a third of the time with large winners. Profit factor is closer to 1.0 than the scalp versions, but it still loses after costs and the drawdowns are far larger.

Not checked: how far back 5-minute VIX, DXY and stock data go. Early years may have run with a weaker trigger.

### Chart window only (23 Aug – 9 Dec 2026)

| Market | Version | Trades | Win % | Avg win | Avg loss | PF | Net $ |
|---|---|---|---|---|---|---|---|
| NQ1! | Default | 68 | 70.6% | 447 | 1,033 | 1.04 | +769 |
| NQ1! | Trigger off | 95 | 69.5% | 433 | 1,050 | 0.94 | -1,858 |
| NQ1! | VIX only (no stocks) | 78 | 67.9% | 443 | 984 | 0.96 | -1,106 |
| NQ1! | Stop beyond the level | 65 | 76.9% | 450 | 1,161 | 1.29 | +5,068 |
| NQ1! | Exit when VIX turns back | 68 | 61.8% | 442 | 790 | 0.90 | -1,966 |
| NQ1! | Both exit changes | 66 | 66.7% | 426 | 1,011 | 0.84 | -3,487 |
| GC1! | Default | 66 | 77.3% | 351 | 862 | 1.38 | +4,973 |
| GC1! | Trigger off | 93 | 74.2% | 345 | 858 | 1.16 | +3,192 |
| GC1! | Stop beyond the level | 62 | 75.8% | 345 | 1,020 | 1.06 | +911 |
| GC1! | Exit when dollar turns back | 65 | 66.2% | 311 | 563 | 1.08 | +977 |
| GC1! | Both exit changes | 64 | 67.2% | 311 | 561 | 1.13 | +1,572 |

The short window looked profitable for the default and the level-stop versions. The 14-year run shows that was a favourable stretch.

## 2. Video method — `socrates_video_method_backtest_v1.pine`

Built from his "My strategy" video as described: multi-touch 4H lines, 1H close through a line, retest, stocks + VIX confirming. NQ1!, chart window only.

| Trend filter | Trades | Win % | Avg R | PF | Net $ |
|---|---|---|---|---|---|
| Off | 36 | 30.6% | -0.31 | 0.48 | -19,427 |
| Daily | 17 | 35.3% | -0.29 | 0.57 | -7,532 |
| 4H | 25 | 32.0% | -0.17 | 0.61 | -9,813 |
| Daily + 4H | 14 | 35.7% | -0.23 | 0.63 | -5,578 |

His streams show he mostly fades levels and rarely takes the break-and-retest he describes, so this model tests the description, not the practice.

## 3. Alert engine rules — `socrates_confluence_backtest_v1.pine`

NQ1!, chart window only.

- **Live rules:** 1 trade in 3.5 months (-$54.50). The signal funnel shows the 14-bar 60% volume-dominance rule removes almost everything: 261 bars pass level + wick + volume size (14 in regular hours), 6 pass dominance.
- **Short-window dominance (3 bars, 55%):** 4 trades, 25% wins, -$1,253.
- **Plus volume 1.2x and proximity 0.25x ATR:** 25 trades, 44% wins, PF 0.48, -$11,598.

## What his streams show that the rules don't

- He fades levels far more than he trades breakouts, and enters mid-candle on the 5-minute.
- VIX turning is his main trigger on NQ ("my number one piece of confirmation"); the dollar on gold.
- He uses no hard stop; he cuts by feel when VIX turns back, volume flips, or a dollar cap is hit.
- Exits are quick dollar scalps (1–10 minutes) or the next level.
- Several streamed days were net losers; his 60–80% win rate is his own claim.

## Not yet tried

- "VIX at its own daily level" (the switch exists in the fade script, off by default).
- Second/third touch preference; skipping news days, Mondays and Friday afternoons.
