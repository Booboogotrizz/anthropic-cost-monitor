# Anthropic API Cost Monitor

Polls the [Anthropic Cost API](https://docs.anthropic.com/en/api/cost-api) for
month-to-date spend and pings Telegram when thresholds are crossed. Alerts fire
once per threshold per calendar month — no spam.

Useful if you've set a hard cap on your Anthropic account and want a heads-up
before the cap actually trips and pauses your service.

## Thresholds

| Level | Default | Message |
|---|---|---|
| Warn | $18 | "Add credits to continue uninterrupted" |
| Escalate | $22 | "Approaching hard cap" |
| Cap | $25 | "Service is paused" |

All three thresholds are configurable in `.env`. The hard cap itself is set in
the Anthropic console (Billing → Limits) — this script only notifies on the way
there.

## Prerequisites

1. **Organization account** at [platform.claude.com](https://platform.claude.com) — individual accounts return 403 from the Cost API
2. **Admin API key** (`sk-ant-admin-...`) — different from your regular API key, created at Settings → Admin Keys
3. **Telegram bot token + numeric chat ID** — from [@BotFather](https://t.me/BotFather) and [@userinfobot](https://t.me/userinfobot) respectively
4. **Python 3.10+** with `requests` and `python-dotenv`

## Setup

```powershell
git clone https://github.com/Booboogotrizz/anthropic-cost-monitor
cd anthropic-cost-monitor

# Install deps
py -m pip install requests python-dotenv

# Create .env from template
copy .env.example .env
notepad .env
# Fill in admin key, bot token, chat ID, thresholds — save
```

## Test run

```powershell
py api_balance_monitor.py
```

- Under all thresholds: writes a log line, no Telegram message
- Over a threshold not yet fired this month: sends Telegram, marks fired in `state.json`
- Over a threshold already fired this month: no duplicate ping

## Scheduled task (Windows)

```powershell
# Run once as Administrator
.\install-scheduled-task.ps1
```

This creates a task named `AnthropicCostMonitor` that runs every 6 hours.

For cron (Linux/macOS):
```cron
0 */6 * * * cd /path/to/anthropic-cost-monitor && /usr/bin/python3 api_balance_monitor.py
```

## Files

| File | Purpose |
|---|---|
| `api_balance_monitor.py` | The script |
| `.env.example` / `.env` | Config — `.env` is gitignored |
| `state.json` | Tracks which alerts have fired this month (auto-created) |
| `monitor.log` | Append-only log of every run (auto-created) |
| `install-scheduled-task.ps1` | Windows Task Scheduler installer |

## If you don't have an org account

The Cost API requires an organization account; individual accounts get 403. In
that case, your options are:

1. Upgrade to an org account at platform.claude.com (free for solo orgs)
2. Rely on Anthropic's native email alerts at 80% threshold

## License

MIT
