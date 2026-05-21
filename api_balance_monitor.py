#!/usr/bin/env python3
"""
API Balance Monitor
Queries Anthropic Cost API for month-to-date spend, sends Telegram alert
when thresholds are crossed. De-duplicates alerts so it only pings once per
threshold per calendar month.

Requires an Anthropic Admin API key (sk-ant-admin...) — organization account only.

Config via .env (see .env.example). Runs via Windows Task Scheduler.
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

SCRIPT_DIR = Path(__file__).resolve().parent
load_dotenv(SCRIPT_DIR / ".env")

ADMIN_API_KEY = os.environ.get("ANTHROPIC_ADMIN_API_KEY", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
WARN_USD = float(os.environ.get("WARN_THRESHOLD_USD", "18.00"))
ESCALATE_USD = float(os.environ.get("ESCALATE_THRESHOLD_USD", "22.00"))
CAP_USD = float(os.environ.get("HARD_CAP_USD", "25.00"))

STATE_FILE = SCRIPT_DIR / "state.json"
LOG_FILE = SCRIPT_DIR / "monitor.log"


def log(msg: str) -> None:
    stamp = datetime.now(timezone.utc).isoformat()
    line = f"{stamp} {msg}"
    print(line)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def fail(msg: str, code: int = 1) -> None:
    log(f"ERROR: {msg}")
    sys.exit(code)


def require_config() -> None:
    missing = []
    if not ADMIN_API_KEY:
        missing.append("ANTHROPIC_ADMIN_API_KEY")
    if not TELEGRAM_BOT_TOKEN:
        missing.append("TELEGRAM_BOT_TOKEN")
    if not TELEGRAM_CHAT_ID:
        missing.append("TELEGRAM_CHAT_ID")
    if missing:
        fail(f"missing required env vars: {', '.join(missing)}")


def get_month_spend_usd() -> float:
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    url = "https://api.anthropic.com/v1/organizations/cost_report"
    params = {
        "starting_at": month_start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ending_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    headers = {
        "anthropic-version": "2023-06-01",
        "x-api-key": ADMIN_API_KEY,
        "User-Agent": "AnthropicCostMonitor/1.0",
    }

    r = requests.get(url, params=params, headers=headers, timeout=30)
    if r.status_code == 401:
        fail("401 from Cost API — admin key invalid or not from an org account")
    if r.status_code == 403:
        fail("403 from Cost API — admin key lacks permissions or account is individual (not org)")
    r.raise_for_status()

    data = r.json()
    total_cents = 0.0
    for bucket in data.get("data", []):
        for result in bucket.get("results", []):
            total_cents += float(result.get("amount", 0))
    return total_cents / 100.0


def send_telegram(message: str) -> None:
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    r = requests.post(
        url,
        json={"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "Markdown"},
        timeout=15,
    )
    r.raise_for_status()


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except json.JSONDecodeError:
            return {}
    return {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2))


def current_month_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def main() -> None:
    require_config()
    spend = get_month_spend_usd()
    log(f"month-to-date spend: ${spend:.2f} (warn ${WARN_USD} / esc ${ESCALATE_USD} / cap ${CAP_USD})")

    state = load_state()
    month = current_month_key()
    fired = set(state.get(month, []))

    alerts = []
    if spend >= CAP_USD and "cap" not in fired:
        alerts.append(("cap", f"🛑 *API HARD CAP HIT* — ${spend:.2f} of ${CAP_USD:.2f}. Service is paused until next month or cap increase."))
    if spend >= ESCALATE_USD and "escalate" not in fired:
        alerts.append(("escalate", f"⚠️ *API spend at ${spend:.2f}* — approaching ${CAP_USD:.2f} hard cap. Add credits or raise cap soon."))
    if spend >= WARN_USD and "warn" not in fired:
        alerts.append(("warn", f"💰 *API spend at ${spend:.2f}* of ${CAP_USD:.2f} budget. Add credits to continue uninterrupted."))

    for key, msg in alerts:
        try:
            send_telegram(msg)
            fired.add(key)
            log(f"sent alert: {key}")
        except Exception as e:
            log(f"telegram send failed ({key}): {e}")

    state[month] = sorted(fired)
    # Clean old months from state
    state = {k: v for k, v in state.items() if k >= month}
    save_state(state)


if __name__ == "__main__":
    main()
