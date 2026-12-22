"""Append-only record of what the app did: one JSON line per action.

Never pass email bodies, tokens or keys in `args`. IDs and search queries are fine.
"""

import json
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any, Literal

from config.settings import get_settings

Outcome = Literal["ok", "refused", "error", "cancelled"]


def log_action(tool: str, args: Mapping[str, Any], outcome: Outcome) -> None:
    """Add one line to actions.log."""
    entry = {
        "ts": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tool": tool,
        "args": dict(args),
        "outcome": outcome,
    }
    path = get_settings().actions_log
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")


@contextmanager
def logged_action(tool: str, args: Mapping[str, Any]) -> Iterator[None]:
    """Log the block inside `with` exactly once, whether it works or fails.

    Only the outcome is logged, never the error text, because that could
    contain private data.
    """
    try:
        yield
    except KeyboardInterrupt:
        log_action(tool, args, "cancelled")
        raise
    except BaseException:
        log_action(tool, args, "error")
        raise
    log_action(tool, args, "ok")
