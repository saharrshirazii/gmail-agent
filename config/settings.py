"""Settings for the whole app, read from `.env` (see `.env.example`).

A real environment variable wins over the same name in `.env`.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

PROJECT_ROOT = Path(__file__).resolve().parent.parent

READONLY_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"

# The scopes Sahar has approved so far (Constitution, Article IV). A later step
# that needs more permission adds its scope here, after approval.
APPROVED_SCOPES = (READONLY_SCOPE,)


class ConfigError(Exception):
    """A setting in `.env` has a value the app can't use."""


@dataclass(frozen=True)
class Settings:
    credentials_file: Path
    token_file: Path
    scopes: tuple[str, ...]
    actions_log: Path
    search_default_limit: int
    search_max_limit: int
    body_max_chars: int
    thread_max_messages: int


def load_settings(values: Mapping[str, str | None]) -> Settings:
    """Build Settings from name/value pairs. A missing or blank value means the default."""

    def text(name: str, default: str) -> str:
        return (values.get(name) or "").strip() or default

    def path(name: str, default: str) -> Path:
        # Joining keeps absolute paths as they are and anchors relative ones at the repo root.
        return PROJECT_ROOT / Path(text(name, default)).expanduser()

    def positive_int(name: str, default: int) -> int:
        raw = text(name, str(default))
        if not raw.isdecimal() or int(raw) < 1:
            raise ConfigError(f"{name} in .env must be a whole number of at least 1, not '{raw}'.")
        return int(raw)

    scopes = tuple(text("GMAIL_SCOPES", READONLY_SCOPE).split())
    if set(scopes) != set(APPROVED_SCOPES):
        raise ConfigError(
            f"GMAIL_SCOPES in .env must be exactly: {' '.join(APPROVED_SCOPES)}. "
            "Other permissions are not approved yet."
        )

    return Settings(
        credentials_file=path("GOOGLE_CREDENTIALS_FILE", "secrets/credentials.json"),
        token_file=path("GOOGLE_TOKEN_FILE", "secrets/token.json"),
        scopes=scopes,
        actions_log=path("ACTIONS_LOG", "actions.log"),
        search_default_limit=positive_int("SEARCH_DEFAULT_LIMIT", 10),
        search_max_limit=positive_int("SEARCH_MAX_LIMIT", 50),
        body_max_chars=positive_int("BODY_MAX_CHARS", 20_000),
        thread_max_messages=positive_int("THREAD_MAX_MESSAGES", 25),
    )


_cached: Settings | None = None


def get_settings() -> Settings:
    """Return the app's settings, reading `.env` only the first time."""
    global _cached
    if _cached is None:
        _cached = load_settings({**dotenv_values(PROJECT_ROOT / ".env"), **os.environ})
    return _cached
