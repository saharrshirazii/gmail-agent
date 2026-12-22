# Plan 001: OAuth and read-only search/read

**Spec:** [spec.md](spec.md) · **Status:** Draft

## Constitution check

| Article | How this plan complies |
|---|---|
| I Gmail only | No agent yet. Only Gmail API calls exist in the code. |
| II Untrusted data | `read_email` / `read_thread` wrap bodies in `<untrusted_email>` tags. |
| III Safety | No write operations exist. No delete calls anywhere. |
| IV Least privilege | Only scope: `https://www.googleapis.com/auth/gmail.readonly`. Secrets git-ignored. |
| V Auditability | `tools/logging.py` writes one JSON line per call to `actions.log`. |
| VI Quality | Plain functions, typed, docstrings, mocked unit tests. |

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

## Project structure after step 1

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
│   ├── test_parsing.py
│   ├── test_gmail_read.py
│   └── test_action_log.py
├── .env.example            # documented settings, no secrets
├── .gitignore
├── pyproject.toml
└── README.md
```

`credentials.json` (downloaded by Sahar) and `token.json` (created on first
sign-in) live in a `secrets/` folder that is git-ignored.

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
4. Otherwise run `InstalledAppFlow.from_client_secrets_file(...).run_local_server(port=0)`.
5. Save the token, with file permissions `0600` on macOS/Linux.
6. On `RefreshError`, delete nothing; raise a friendly `AuthError("Run: python -m agent.cli auth")`.
7. `build("gmail", "v1", credentials=creds, cache_discovery=False)`.

> Note: while the Google app is in **Testing** mode, refresh tokens expire
> after about 7 days, so AC-1.5 will happen weekly. That's expected.

## Tool contracts (`tools/gmail_read.py`)

Each function takes an injected `service` (so tests pass a fake), returns plain
dataclasses, and logs itself.

```python
def search_emails(service, query: str, max_results: int = 10) -> list[EmailSummary]:
    """Search Gmail with Gmail query syntax (e.g. 'from:alice is:unread').
    Returns id, thread_id, date, sender, subject, snippet for each match."""

def read_email(service, message_id: str) -> Email:
    """Read one email by message ID. Body is plain text, wrapped as untrusted data."""

def read_thread(service, thread_id: str) -> Thread:
    """Read every message in a thread, oldest first."""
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
  converted with BeautifulSoup (`get_text("\n")`, collapse blank lines).
- Decode with `base64.urlsafe_b64decode` (pad to a multiple of 4).
- Truncate at `BODY_MAX_CHARS` and append `[truncated]`.
- Wrap: `<untrusted_email id="{id}">\n{body}\n</untrusted_email>`; escape any
  literal `</untrusted_email>` inside the body so an attacker can't close the tag.

## Error handling

| Case | Behaviour |
|---|---|
| `HttpError` 404 | `NotFoundError` → CLI prints `Email not found.` |
| `HttpError` 400 on search | CLI prints Gmail's message. |
| `HttpError` 429 / 5xx | Retry with exponential backoff (the client's `num_retries=3`). |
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
  account; tick them in `tasks.md` T020.

## Risks

| Risk | Mitigation |
|---|---|
| Consent screen not set up correctly | Step-by-step `setup-checklist.md`. |
| 7-day token expiry in Testing mode | Clear "run auth again" message. |
| Odd MIME structures | Fixtures from real (test-account) emails. |
