# n8n Setup — Socrates Alert Receiver v1

Step-by-step to get `n8n-workflows/socrates-alert-receiver.v1.json` running on `lpinvestments.app.n8n.cloud`. Time estimate: ~15 min the first time.

## What this workflow does

Receives Pine Script alert webhooks from TradingView, validates them, dedupes by `alert_id`, writes every event to `socrates.alerts` in Supabase, checks the news-release blackout window, and posts A+/A/B grades to the Socrates Signals Telegram channel. C-grade events are DB-only (backtest corpus).

See `docs/architecture/n8n-workflow.md` for the full node graph and design rationale.

## Prerequisites

- n8n cloud instance: `lpinvestments.app.n8n.cloud` (you have access)
- Supabase project: `LPI Software` (ref `yrjxafiqsydkkpehyzec`), `socrates` schema already migrated. (The earlier `LPI Website Storage` project, ref `rotfkasubwpgzlqmlclt`, no longer exists.)
- TradingView account with 2-factor authentication turned on. TradingView refuses webhooks without it.
- Telegram bot token (post-revoke fresh token) for `LPI Socrates alerts bot`
- Telegram channel chat_id: `-1003961335144` (Socrates Signals)
- A random ~32-char string to use as the webhook shared secret

---

## 1. Generate a webhook secret

Any high-entropy string. Easy options:

**PowerShell:**
```powershell
-join ((48..57) + (65..90) + (97..122) | Get-Random -Count 32 | ForEach-Object {[char]$_})
```

**Or just type one:** anything random ≥ 24 chars works. Save it — you'll paste it in two places (n8n + TradingView).

---

## 2. Import the workflow

1. Open `https://lpinvestments.app.n8n.cloud`
2. Top right → **Workflows** → **+ Add Workflow** (or use the workflow list page's import option)
3. In the workflow editor, click the **⋮** menu (top right) → **Import from File**
4. Select `C:\Users\nlazz\Projects\socrates-confluence-engine\n8n-workflows\socrates-alert-receiver.v1.json`
5. The canvas should now show 11 nodes wired together. **Don't activate yet** — credentials and env vars come next.

You'll see warnings on nodes that reference missing credentials. That's expected.

---

## 3. Set n8n environment variables

n8n cloud → **Settings** → **Variables** (or **Environment variables** depending on plan). Add:

| Variable | Value |
|---|---|
| `SOCRATES_WEBHOOK_TOKEN` | the secret you generated in step 1 |
| `SOCRATES_TELEGRAM_CHAT_ID` | `-1003961335144` |

If your n8n plan doesn't have a Variables panel, you can hardcode them in the **Validate & Auth** and **Format Telegram message** code nodes instead — search for `$env.SOCRATES_WEBHOOK_TOKEN` and `$env.SOCRATES_TELEGRAM_CHAT_ID` and replace with string literals. Env vars are cleaner if available.

---

## 4. Create the Postgres credential (Supabase)

The workflow signs in as its own database user, `n8n_socrates`, not as the main `postgres` user. That user can read and write `socrates.alerts` and read `socrates.release_calendar`, and nothing else. Its password is separate from the main database password, so setting or changing it does not affect anything else that uses the LPI Software database.

```
Host:      aws-1-us-east-1.pooler.supabase.com
Port:      5432
Database:  postgres
User:      n8n_socrates.yrjxafiqsydkkpehyzec
Password:  <the n8n_socrates password>
SSL:       Require
```

### Setting or changing the password

Run this in the Supabase SQL editor for LPI Software, then enter the same password in the n8n credential:

```sql
alter role n8n_socrates with password 'YOUR-PASSWORD-HERE';
```

If part of the line is highlighted, the button reads "Run selected" and only runs the highlighted part. Click an empty area first.

### Recreating the user from scratch

```sql
create role n8n_socrates login noinherit;
grant usage on schema socrates to n8n_socrates;
grant select, insert, update on socrates.alerts to n8n_socrates;
grant select on socrates.release_calendar to n8n_socrates;
create policy n8n_socrates_all on socrates.alerts for all to n8n_socrates using (true) with check (true);
create policy n8n_socrates_read on socrates.release_calendar for select to n8n_socrates using (true);
```

Both tables have row-level security on, so the two policies are required.

In n8n:

1. Open the **Upsert into socrates.alerts** node
2. Under **Credential for Postgres account**, click **Create New**
3. Name it: `Supabase - LPI Software (socrates)`
4. Fill in the connection details above
5. Click **Save** — n8n tests the connection. Should say "Connection successful."
6. Open the **Check release window**, **Mark delivered_to_telegram**, and **Mark release_window_check (suppressed)** nodes — assign the same credential (the dropdown should now list it).

> The credential ID in the workflow JSON is the placeholder `REPLACE_WITH_POSTGRES_CRED_ID`. When you assign your real credential, n8n updates the reference automatically.

---

## 5. Create the Telegram credential

1. Open the **Telegram sendMessage** node
2. Under **Credential for Telegram API**, click **Create New**
3. Name it: `Socrates Telegram Bot`
4. **Access Token**: paste your post-revoke fresh bot token
5. Click **Save** — n8n calls `getMe` to verify. Should show the bot's username.

---

## 6. Activate and copy the webhook URL

1. Top right of the workflow editor: toggle **Active** to ON
2. Open the **Webhook (TradingView)** node — copy the **Production URL** (looks like `https://lpinvestments.app.n8n.cloud/webhook/socrates/alert`)
3. The full TradingView webhook URL is:
   ```
   https://lpinvestments.app.n8n.cloud/webhook/socrates/alert?token=<your-secret>
   ```

---

## 7. Wire up TradingView

In your TradingView chart with the indicator loaded (the Confluence Alert Engine, or Socrates Levels + Alerts):

1. Right-click chart → **Add alert** (or the bell icon top right)
2. **Condition**: pick the indicator (`SCAE_v1_lite` or `SLA_v1`) in the first dropdown. **Any alert() function call** is at the top of the operator dropdown below it (the one that starts on "Crossing").
3. **Message** field: leave blank (Pine emits the JSON via `alert()`, this field is ignored)
4. **Notifications tab** → enable **Webhook URL**, paste:
   ```
   https://lpinvestments.app.n8n.cloud/webhook/socrates/alert?token=<your-secret>
   ```
5. **Expiration**: open-ended (or set per your TradingView plan)
6. Click **Create**

---

## 8. Smoke test

### Quickest — send the test file

```powershell
$s = Read-Host "Paste secret"; Invoke-RestMethod -Method Post -Uri ("https://lpinvestments.app.n8n.cloud/webhook/socrates/alert?token=" + $s.Trim()) -ContentType 'application/json' -InFile 'n8n-workflows	est-payload-levels.json'
```

It prints `Workflow was started` as soon as n8n receives it, whether or not the rest succeeds. Check the workflow's **Executions** tab for a green row. The workflow ignores a repeat of the same `alert_id`, so delete the test row (or change the id in the file) before sending it again:

```sql
delete from socrates.alerts where alert_id like '%_TEST%';
```

A failed run can be re-sent from the Executions tab with **Retry execution**, without the secret.


### Option A — fire a real test alert from Pine

In TV's Pine Editor, temporarily add at the very bottom of the script:

```pinescript
if barstate.islast
    alert('{"schema_version":"1.0","alert_id":"evt_smoke_test","timestamp_utc":"2026-05-24T13:34:00Z","timestamp_et":"2026-05-24T09:34:00-04:00","symbol":"NQ1!","timeframe":"5","setup_type":"E","setup_name":"Daily H/L Retest","grade":"A+","grade_points":7.5,"direction":"short","price":18500.25,"stop_price":18510,"stop_distance_points":9.75,"stop_distance_dollars_per_contract":195,"target_1":18475,"target_2":18450,"target_1_dollars_per_contract":505,"level":{"type":"prior_day_high","price":18495,"freshness_bars":47},"volume":{"bull_pct":32,"bear_pct":68,"bar_volume_vs_20avg":1.84,"flip_detected":true},"confluences":["prior_day_high","4h_supply_zone","ny_open"],"correlation_check":{},"session":{"window":"primary","ict_zone":"ny_open"},"playbook_checklist":{},"notes":"smoke test"}', alert.freq_once_per_bar_close)
```

Save the script. The next bar close should fire the test alert through the full pipeline. **Remove the test block after.**

### Option B — fire a raw curl (faster, no Pine edits)

In PowerShell (replace `<your-secret>`):

```powershell
$body = Get-Content -Raw -Encoding UTF8 -Path "C:\Users\nlazz\Projects\socrates-confluence-engine\n8n-workflows\test-payload.json"
Invoke-RestMethod -Method Post `
  -Uri "https://lpinvestments.app.n8n.cloud/webhook/socrates/alert?token=<your-secret>" `
  -ContentType "application/json; charset=utf-8" `
  -Body $body
```

> **Windows PowerShell 5.1 encoding gotcha.** Without `-Encoding UTF8`, `Get-Content` reads files using the system codepage (usually Windows-1252), which mangles any non-ASCII chars. Always pass `-Encoding UTF8` when reading JSON/YAML/UTF-8 files for HTTP bodies.

(Create `n8n-workflows/test-payload.json` from the JSON shown in Option A — same payload, just save it as a file.)

### Expected behavior

| Check | How to verify |
|---|---|
| Row in `socrates.alerts` | Supabase Table Editor → `socrates.alerts` schema → one row with `alert_id = evt_smoke_test`, `is_new = true` (well, the row exists), `delivered_to_telegram = true` |
| Message in Telegram | Socrates Signals channel shows the formatted A+ alert |
| Idempotency | Re-run the curl → no duplicate row, no second Telegram message |
| C-grade is DB-only | Change `"grade":"A+"` to `"grade":"C"` in the payload, change `alert_id` to a new value → row appears in Supabase, NO Telegram message |

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| n8n execution: "SOCRATES_WEBHOOK_TOKEN env var is not set" | Variables not configured in step 3 | Add env var or hardcode in Code node |
| 401: invalid token | Webhook URL is missing or wrong `?token=` | Re-check the URL TradingView calls |
| 400: missing required field | Pine payload is malformed | Inspect the execution's "Webhook" node input in n8n |
| Postgres: relation "socrates.alerts" does not exist | Migration didn't apply, or wrong credential | Re-check Supabase project + that migration `20260524035154_socrates_initial_schema` shows in `list_migrations` |
| Telegram: chat not found | `SOCRATES_TELEGRAM_CHAT_ID` wrong, or bot kicked from channel | Re-verify `-1003961335144` and that the bot is still admin |
| Telegram: 401 Unauthorized | Bot token wrong/revoked | Update the credential with the current token |
| Workflow doesn't trigger | Workflow not Active, or TradingView using **Test URL** instead of **Production URL** | Toggle Active on; use Production URL from the webhook node |

## Operational notes

- **Test vs Production URLs.** n8n's webhook node exposes two URLs. Test URL only works while you're editing the workflow with the Listen for test event button pressed. Production URL works whenever the workflow is Active. TradingView must use the Production URL.
- **Execution logs.** Every webhook hit creates an n8n execution row. Useful for debugging. Workflow settings have `saveDataErrorExecution: 'all'` so failures are kept indefinitely.
- **Schema changes.** If the Pine payload schema bumps to 2.0, update the `Validate & Auth` node's version check first, then add migration `0002_*.sql` for any new columns, then update the Upsert node's SQL.
- **Credential rotation.** Webhook secret rotates by updating the n8n env var AND the TradingView alert URL in lockstep. Telegram token rotates via BotFather → update credential. Postgres password rotates via Supabase dashboard → update credential.

## Reference

- Workflow source: `n8n-workflows/socrates-alert-receiver.v1.json`
- Architecture: `docs/architecture/n8n-workflow.md`
- Decisions: `docs/decisions/0001-chat-3-decisions.md`
- Supabase schema: `supabase/migrations/0001_socrates_initial.sql`
- Pine: `pine-scripts/socrates_confluence_alert_engine_v1.pine` (v1.0.1)
