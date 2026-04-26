"""
main.py — Continuous multi-county scraper (cron-like)

Runs every enabled county's scraper on its configured cron schedule.
On startup: fires each job once immediately, then schedules subsequent
runs via APScheduler. Blocks until Ctrl+C.

Per-county cron expression is read from config/counties_extended.json
(`cron` field). If absent, falls back to DEFAULT_CRON below.

Usage:
    cd scraper
    python main.py
"""
from __future__ import annotations

import importlib
import json
import logging
import sys
import traceback
from datetime import datetime
from pathlib import Path

_SCRAPER_DIR = Path(__file__).parent
if str(_SCRAPER_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRAPER_DIR))

try:
    from dotenv import load_dotenv
    _env_file = _SCRAPER_DIR / ".env"
    if _env_file.exists():
        load_dotenv(str(_env_file))
except ImportError:
    pass

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from common import LOGS_DIR

# Default cron: every 6 hours at minute 0.
DEFAULT_CRON = "0 */6 * * *"

LOGS_DIR.mkdir(parents=True, exist_ok=True)

_fmt = logging.Formatter("%(asctime)s %(message)s")

_success_log = logging.getLogger("run.success")
_sh = logging.FileHandler(LOGS_DIR / "success.log", encoding="utf-8")
_sh.setFormatter(_fmt)
_success_log.addHandler(_sh)
_success_log.addHandler(logging.StreamHandler(sys.stdout))
_success_log.setLevel(logging.INFO)

_error_log = logging.getLogger("run.error")
_eh = logging.FileHandler(LOGS_DIR / "error.log", encoding="utf-8")
_eh.setFormatter(_fmt)
_error_log.addHandler(_eh)
_error_log.addHandler(logging.StreamHandler(sys.stderr))
_error_log.setLevel(logging.ERROR)

CONFIG_PATH = _SCRAPER_DIR / "config" / "counties_extended.json"

MODULE_MAP: dict[str, str] = {
    "hcad": "hcad",
    "dallas": "dallas",
    "travis": "travis",
    "tarrant": "tarrant",
    "bexar": "bexar",
    "collin": "collin",
    "fortbend": "fortbend",
}


def load_enabled_counties() -> list[dict]:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        data = json.load(f)
    return [c for c in data["counties"] if c.get("enabled", False)]


def run_county(county: dict) -> None:
    """Run one county's scraper. Swallows all exceptions so the scheduler stays alive."""
    name: str = county["name"]
    mod_key = name.lower().replace(" ", "")
    mod_name = MODULE_MAP.get(mod_key)

    if not mod_name:
        _error_log.error("COUNTY=%s ERROR=no module mapping", name)
        return

    started = datetime.now().isoformat(timespec="seconds")
    print(f"[{started}] [scheduler] START {name}")

    try:
        mod = importlib.import_module(mod_name)
        if not hasattr(mod, "main") or not callable(mod.main):
            _error_log.error("COUNTY=%s ERROR=module has no main()", name)
            return
        mod.main()
        _success_log.info("COUNTY=%-12s completed", name)
        print(f"[scheduler] OK    {name}")
    except Exception as exc:
        tb = traceback.format_exc()
        _error_log.error("COUNTY=%s ERROR=%s\n%s", name, exc, tb)
        print(f"[scheduler] FAIL  {name}: {exc}")


def build_scheduler() -> BlockingScheduler:
    sched = BlockingScheduler()
    counties = load_enabled_counties()

    if not counties:
        print("No enabled counties in config/counties_extended.json")
        return sched

    now = datetime.now()
    for county in counties:
        name = county["name"]
        cron_expr = county.get("cron") or DEFAULT_CRON
        try:
            trigger = CronTrigger.from_crontab(cron_expr)
        except Exception as exc:
            print(f"[scheduler] bad cron '{cron_expr}' for {name}: {exc} — using default")
            trigger = CronTrigger.from_crontab(DEFAULT_CRON)

        # Capture the county value in a default arg so all jobs don't share the last one.
        sched.add_job(
            lambda c=county: run_county(c),
            trigger,
            id=name,
            name=name,
            max_instances=1,
            coalesce=True,
            next_run_time=now,  # fire once immediately on boot
        )
        print(f"[scheduler] registered {name:<12} cron='{cron_expr}'")

    return sched


if __name__ == "__main__":
    scheduler = build_scheduler()
    print("\n[scheduler] running — press Ctrl+C to stop\n")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        print("\n[scheduler] shutting down…")
        scheduler.shutdown(wait=False)
