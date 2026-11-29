"""Settings, from the environment. The only place the engine reads them.

    ZENMONEY_TOKEN             a Zenmoney API token (https://zerro.app/token)
    FINANCE_DB                 the local copy of Zenmoney, a SQLite file
                               (default: data/finance.db beside this package)
    PLAN_FILE                  the plan, a markdown file (default: example/plan.md)
    FINANCE_LOCAL_CURRENCY     the currency the family spends in (default RSD)
    FINANCE_SAVINGS_CURRENCY   the currency savings and the forecast are in (default EUR)

Tests change these attributes directly.
"""

import datetime
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent

ZENMONEY_TOKEN = os.environ.get("ZENMONEY_TOKEN") or None
FINANCE_DB = Path(os.environ.get("FINANCE_DB") or HERE / "data" / "finance.db")
PLAN_FILE = Path(os.environ.get("PLAN_FILE") or HERE / "example" / "plan.md")
LOCAL = (os.environ.get("FINANCE_LOCAL_CURRENCY") or "RSD").upper()
SAVINGS = (os.environ.get("FINANCE_SAVINGS_CURRENCY") or "EUR").upper()


def local_now() -> datetime.datetime:
    return datetime.datetime.now()
