# Implementation Plan: OAuth sign-in and read-only search/read

**Branch**: `feature/001-oauth-readonly` | **Date**: 2026-12-21 (updated 2026-12-22) | **Spec**: [spec.md](./spec.md)

## Summary

Sign in to a test Gmail account with Google's desktop OAuth flow using only the
`gmail.readonly` permission, save the token locally (git-ignored), and offer three
read-only tools (`search_emails`, `read_email`, `read_thread`) through a small
command-line tool. Every call is logged to `actions.log`. No AI in this step; the
tools are plain Python functions that step 2 will wrap for the Claude Agent SDK.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: `google-api-python-client`, `google-auth`, `google-auth-oauthlib`, `python-dotenv`, `beautifulsoup4`

**Storage**: local files only: `secrets/token.json`, `actions.log`

**Testing**: `pytest`, `pytest-mock`, with a fake Gmail service serving JSON fixtures

**Target Platform**: macOS, Linux and Windows desktop

**Project Type**: CLI (later: agent)

**Performance Goals**: none for now (Sahar, 2026-12-22)

**Constraints**: read-only permission; body cut at 20,000 characters; thread capped at 25 messages; search default 10, max 50

**Scale/Scope**: one user, one test account

## Constitution Check

*GATE: must pass before implementation. Re-check after design changes.*

| Article | How this plan complies |
|---|---|
| I Gmail only | No agent yet. Only Gmail API calls exist in the code. |
| II Untrusted data | `read_email` / `read_thread` wrap bodies in `<untrusted_email>` tags. |
| III Safety | No write operations exist. No delete calls anywhere. |
| IV Least privilege | Only scope: `https://www.googleapis.com/auth/gmail.readonly`. Secrets git-ignored. |
| V Auditability | `tools/action_log.py` writes one JSON line per call to `actions.log`. |
| VI Quality | Plain functions, typed, docstrings, mocked unit tests. |
| VII Ask, don't assume | No AI choices in this step; open items are marked NEEDS CLARIFICATION in the spec. |

Result: **pass**, no violations.

## Technology choices

| Need | Choice | Why |
|---|---|---|
| Language | Python 3.11+ | Required by the brief; good type hints. |
| Packaging | `pyproject.toml` + **uv** (`uv.lock` committed) | One file for deps; uv is fast and also installs Spec Kit. |
| Gmail API client | `google-api-python-client` | Official Google client. |
| OAuth | `google-auth`, `google-auth-oauthlib` (`InstalledAppFlow.run_local_server`) | Official desktop-app flow: opens a browser, catches the redirect on localhost. |
| Settings | `python-dotenv` + a small `config/settings.py` | Reads `.env`. |
| HTML to text | `beautifulsoup4` | Simple, reliable. |
| Tests | `pytest`, `pytest-mock` | Standard. |
| Lint / types | `ruff`, `mypy` (optional) | Fast feedback. |

The Claude Agent SDK (`claude-agent-sdk`) is **not** added in this step. It
arrives in step 2, where each function below gets a thin `@tool` wrapper.

## Project Structure

### Documentation (this feature)

```text
specs/001-oauth-readonly/
├── spec.md
├── plan.md               # this file
├── tasks.md
└── setup-checklist.md    # manual Google Cloud / Anthropic / tooling setup
```

No separate research.md, data-model.md or contracts/: the technology choices,
data shapes and tool contracts are small enough to live in this file.

### Source Code (repository root)

```
gmail-agent/
├── agent/
│   ├── __init__.py
│   └── cli.py              # `python -m agent.cli auth|search|read|thread`
├── tools/
│   ├── __init__.py
│   ├── gmail_client.py     # builds the authorised Gmail service (only place that knows OAuth)
│   ├── gmail_read.py       # search_emails, read_email, read_thread
│   ├── parsing.py          # MIME walking, base64url decode, HTML→text, truncation, wrapping
│   └── action_log.py       # append-only JSON-lines logger for actions.log
├── config/
│   ├── __init__.py
│   └── settings.py         # loads .env; paths, limits, scopes
├── tests/
│   ├── conftest.py         # fake Gmail service fixture
│   ├── fixtures/           # sample Gmail API JSON responses
│   └── test_*.py           # one file per area, see tasks.md
├── .env.example            # documented settings, no secrets
├── .gitignore
├── pyproject.toml
└── README.md
```

`credentials.json` (downloaded by Sahar) and `token.json` (created on first
sign-in) live in a `secrets/` folder that is git-ignored.

**Structure Decision**: single project at the repository root using the folders
named in the project brief (`agent/`, `tools/`, `config/`, `tests/`) instead of
Spec Kit's default `src/` layout.

## Configuration (`.env`)

```dotenv
# Step 2 onwards; not needed for step 1
ANTHROPIC_API_KEY=
CLAUDE_MODEL=claude-opus-5-6

GOOGLE_CREDENTIALS_FILE=secrets/credentials.json
GOOGLE_TOKEN_FILE=secrets/token.json
GMAIL_SCOPES=https://www.googleapis.com/auth/gmail.readonly
ACTIONS_LOG=actions.log
SEARCH_DEFAULT_LIMIT=10
SEARCH_MAX_LIMIT=50
BODY_MAX_CHARS=20000
THREAD_MAX_MESSAGES=25
```

## OAuth flow (`tools/gmail_client.py`)

1. If `token.json` exists, load it with `Credentials.from_authorized_user_file`.
2. If the saved token's scopes differ from `GMAIL_SCOPES`, ignore it and sign in
   again (this is how later steps add scopes safely).
3. If expired and it has a refresh token, call `creds.refresh(Request())`.
4. Only the `auth` command opens a browser; every other command prints "run auth" instead.
   `auth` reuses a working sign-in, and otherwise runs `InstalledAppFlow.from_client_secrets_file(...).run_local_server(port=0)`.
5. Save the token, with file permissions `0600` on macOS/Linux.
6. On `RefreshError`, delete nothing; raise a friendly `AuthError("Run: python -m agent.cli auth")`.
7. `build("gmail", "v1", credentials=creds, cache_discovery=False)`.

> Note: while the Google app is in **Testing** mode, refresh tokens expire
> after about 7 days, so AC-1.5 will happen weekly. That's expected.

## Tool contracts (`tools/gmail_read.py`)

Each function takes an injected `service` (so tests pass a fake), returns plain
dataclasses, and logs itself.

```python
def search_emails(service, query: str, max_results: int | None = None) -> list[EmailSummary]:
    """Search Gmail with Gmail query syntax (e.g. 'from:alice is:unread').
    Returns id, thread_id, date, sender, subject, snippet for each match.
    None means SEARCH_DEFAULT_LIMIT (10); more than SEARCH_MAX_LIMIT (50) is lowered to it."""

def read_email(service, message_id: str) -> Email:
    """Read one email by message ID. Body is plain text, wrapped as untrusted data."""

def read_thread(service, thread_id: str) -> Thread:
    """Read a thread, oldest message first. Only the newest 25 messages are returned."""
```

| Function | Gmail API calls |
|---|---|
| `search_emails` | `users.messages.list(userId="me", q=query, maxResults=n)` then `users.messages.get(format="metadata", metadataHeaders=[From, Subject, Date])` per ID (batched with `new_batch_http_request` if slow) |
| `read_email` | `users.messages.get(userId="me", id=..., format="full")` |
| `read_thread` | `users.threads.get(userId="me", id=..., format="full")` |

Data shapes (`dataclasses`): `EmailSummary`, `Email` (adds `to`, `cc`, `labels`,
`body`, `attachments: list[AttachmentInfo]`), `Thread(id, messages: list[Email])`.

## Parsing rules (`tools/parsing.py`)

- Walk `payload.parts` recursively; prefer `text/plain`, fall back to `text/html`
  converted with BeautifulSoup (line breaks only at block tags and `<br>`, so
  `Hello <b>Bob</b>` stays on one line; collapse blank lines).
- Remove control characters, so an email can't send escape codes to the terminal.
- Decode with `base64.urlsafe_b64decode` (pad to a multiple of 4).
- Truncate at `BODY_MAX_CHARS` and append `[truncated]`.
- Wrap: `<untrusted_email id="{id}">\n{body}\n</untrusted_email>`; escape any
  literal `</untrusted_email>` inside the body so an attacker can't close the tag.

## Error handling

| Case | Behaviour |
|---|---|
| `HttpError` 404, or 400 "Invalid id value" | `NotFoundError` → CLI prints `Email not found.` |
| `HttpError` 400 on search | CLI prints Gmail's message. |
| Other `HttpError` (for example 403, Gmail API not enabled) | CLI prints Gmail's message. |
| `GMAIL_SCOPES` contains anything but `gmail.readonly` | Refused with a message (Constitution, Article IV). |
| `HttpError` 429 / 5xx | Retry with exponential backoff (the client's `num_retries=3`). |
| No network (connection / DNS error) | CLI prints `No connection to Gmail. Check your internet and try again.` |
| Missing `credentials.json` | Friendly message pointing to `setup-checklist.md`. |

## Logging (`tools/action_log.py`)

One JSON line per call, for example:

```json
{"ts":"2026-12-21T15:40:02Z","tool":"read_email","args":{"message_id":"18c..."},"outcome":"ok"}
```

## Test strategy

- **Unit (automatic):** a `FakeGmailService` returns JSON fixtures; tests cover
  multipart, HTML-only, nested parts, attachments, truncation, tag escaping, 404,
  empty search, and that the log line has no body text.
- **Manual (Sahar):** run each acceptance criterion in the spec against the test
  account; tick them in `tasks.md` T031.

## Risks

| Risk | Mitigation |
|---|---|
| Consent screen not set up correctly | Step-by-step `setup-checklist.md`. |
| 7-day token expiry in Testing mode | Clear "run auth again" message. |
| Odd MIME structures | Fixtures from real (test-account) emails. |

## Complexity Tracking

No constitution violations to justify.
