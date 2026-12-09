# Socrates Confluence Alert Engine

LPI's mechanical alert pipeline for the Socrates discretionary framework. Converts a six-indicator confluence read into graded JSON alerts, enriches them, persists every event, and pushes high-grade signals to Telegram.

> **Alerts only — no order execution in v1.** The engine flags setups; the trader sizes and executes manually.

## Architecture

```
+-------------------+      +---------------+      +---------------+
| TradingView /     |      |               |      |  Supabase     |
| Pine Script       | ---> |    n8n Cloud  | ---> |  (alerts log, |
| (5m + 1h charts)  | webhook (1) | webhook | enrich |  release_cal) |
+-------------------+      |   workflow    |      +---------------+
                           |               |              |
                           |               | (2) split by grade
                           |               |              |
                           |               | ---> +---------------+
                           |               |      |  Telegram bot |
                           +---------------+      |  (A+ / A / B) |
                                                  +---------------+
```

1. **TradingView → n8n.** Pine Script emits a JSON payload (Appendix A of the spec) via `alert(..., alert.freq_once_per_bar_close)` when a setup fires above the C threshold. The payload hits the n8n webhook.
2. **n8n enriches and routes.**
   - Validates schema, dedupes by `alert_id`.
   - Pulls fresh correlated-symbol state (optional safety check).
   - Writes every event to Supabase `alerts` table (including filtered/low-grade rows for backtest analysis).
   - Branches by `grade`: A+ → high-priority Telegram with @mention; A → standard; B → silent; C → DB only.
3. **Supabase** is the source of truth for the alert log and the lookup store for the daily economic release calendar (`release_calendar`).
4. **Telegram bot** formats the payload into the trader-facing message and posts to a private channel.

## Repo layout

```
socrates-confluence-engine/
├── docs/
│   ├── Socrates_Investments_Playbook.docx   # original playbook
│   ├── socrates_rules_spec.md               # mechanical spec v1.0 — source of truth
│   ├── n8n-setup.md                         # import + credentials walkthrough
│   ├── backtesting.md                       # how to run + read the backtest
│   ├── architecture/
│   │   └── n8n-workflow.md                  # node graph, schema, failure modes
│   ├── decisions/
│   │   └── 0001-chat-3-decisions.md         # ADR log for Chat #3
│   └── transcripts/                         # source transcripts (00, 01, 02, 04, 05)
├── pine-scripts/
│   ├── socrates_confluence_alert_engine_v1.pine       # FULL — needs NASDAQ + NYSE Arca data subs
│   ├── socrates_confluence_alert_engine_v1_lite.pine  # LITE — needs only CME Group bundle
│   └── socrates_confluence_backtest_v1.pine           # BACKTEST — strategy() version of Lite, no alerts
├── n8n-workflows/
│   ├── socrates-alert-receiver.v1.json      # workflow export (credential-stripped)
│   └── test-payload.json                    # smoke-test JSON for curl + Pine alert()
├── supabase/
│   └── migrations/
│       └── 0001_socrates_initial.sql        # schema socrates + alerts + release_calendar
└── telegram-bot/                            # reserved (no standalone bot in v1)
```

## Build status

| Component | Status | Notes |
|-----------|--------|-------|
| Rules spec | v1.0 — complete | `docs/socrates_rules_spec.md` |
| Pine Script | v1.0.2 — complete | Setups A, B, C, E. C-grade emitted for Supabase backtest corpus. Diagnostic table shows running A+/A/B/C counts. Setup D (VIX/NQ scalp) deferred to v1.1. **Two variants**: `_v1.pine` (Full — needs NASDAQ + NYSE Arca subs) and `_v1_lite.pine` (Lite — runs on CME Group bundle alone, drops SPY/NVDA/QQQ correlations for ~5–10% less precision). See [`docs/pine-script-variants.md`](docs/pine-script-variants.md) for switching. |
| Backtest | Run — no edge found yet | Three strategy scripts for TradingView's Strategy Tester: the alert-engine rules (`socrates_confluence_backtest_v1.pine`), the method as he describes it (`socrates_video_method_backtest_v1.pine`), and the method as he trades it on stream (`socrates_fade_method_backtest_v1.pine`). Best version wins ~71% of trades and still loses over 14 years. Results: [`docs/backtest-results.md`](docs/backtest-results.md). How to run: [`docs/backtesting.md`](docs/backtesting.md). |
| Levels + alerts | v1.0 — live on NQ1! and GC1!, test delivered to Telegram | `pine-scripts/socrates_levels_alerts_v1.pine`. Draws his levels and alerts when price turns at one with VIX/dollar confirming. Decision support only: you make the call. Same alert format as the engine, so the n8n pipeline accepts it. See [`docs/levels-alerts.md`](docs/levels-alerts.md). |
| n8n workflow | v1 — JSON drafted | 11 nodes, exported to `n8n-workflows/`. Awaiting import + credentials + smoke test. See `docs/n8n-setup.md`. |
| Trade review tool | built | `review/build_review.py` writes `review/review.html`: a blind review page over the last ~60 days of setups, with chart timeframes and bar-by-bar play-out. Half the setups are held back for testing rules. |
| Supabase schema | applied | `socrates.alerts` + `socrates.release_calendar` live in LPI Software. Migration committed at `supabase/migrations/0001_socrates_initial.sql`. |
| Telegram bot | active | `LPI Socrates alerts bot` posts to `Socrates Signals` channel. Wiring to n8n happens via credential step. |

## Key references

- Mechanical spec: [`docs/socrates_rules_spec.md`](docs/socrates_rules_spec.md)
- Payload schema (JSON): spec §"Appendix A"
- Confluence grading: spec §9
- Volume veto: spec §10
- Pine source (Full): [`pine-scripts/socrates_confluence_alert_engine_v1.pine`](pine-scripts/socrates_confluence_alert_engine_v1.pine)
- Pine source (Lite): [`pine-scripts/socrates_confluence_alert_engine_v1_lite.pine`](pine-scripts/socrates_confluence_alert_engine_v1_lite.pine)
- Backtest (strategy) source: [`pine-scripts/socrates_confluence_backtest_v1.pine`](pine-scripts/socrates_confluence_backtest_v1.pine) — how to run: [`docs/backtesting.md`](docs/backtesting.md)
- Pine variants comparison + switching guide: [`docs/pine-script-variants.md`](docs/pine-script-variants.md)
- n8n workflow architecture: [`docs/architecture/n8n-workflow.md`](docs/architecture/n8n-workflow.md)
- n8n setup walkthrough: [`docs/n8n-setup.md`](docs/n8n-setup.md)
- n8n workflow export: [`n8n-workflows/socrates-alert-receiver.v1.json`](n8n-workflows/socrates-alert-receiver.v1.json)
- Supabase schema: [`supabase/migrations/0001_socrates_initial.sql`](supabase/migrations/0001_socrates_initial.sql)
- Design decisions (ADRs): [`docs/decisions/`](docs/decisions/)

## Conventions

- **Source of truth for rule logic** is `docs/socrates_rules_spec.md`. Pine and n8n implementations cite spec sections inline (e.g. `// Spec §3 Setup A`).
- **Payload schema** (`schema_version: "1.0"`) is fixed across Pine → n8n → Supabase → Telegram. Schema bumps require a version increment and a migration plan.
- **`[BUILD DEFAULT]` values** in the spec are starting thresholds, not finalized constants. The 30-day validation phase tunes them.
- **Secrets** never enter the repo — see `.gitignore`. Workflow exports must be credential-stripped before commit.

## Infra

- **n8n:** `lpinvestments.app.n8n.cloud`
- **Supabase:** `LPI Software` (ref `yrjxafiqsydkkpehyzec`), schema `socrates`, managed via Supabase MCP
- **Telegram:** bot `LPI Socrates alerts bot`, channel `Socrates Signals` (private)
- **GitHub:** [`NiccoLazzara/Socrates-Trade-Bot`](https://github.com/NiccoLazzara/Socrates-Trade-Bot) (private)
