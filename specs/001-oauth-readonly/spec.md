# Spec 001: OAuth and read-only search/read

**Status:** Draft · **Build step:** 1 of 7 · **Owner:** Sahar
**Depends on:** nothing · **Unblocks:** 002 Agent loop

## Why

Before an AI agent can do anything in Gmail, the app must be able to sign in to
a Gmail account safely and read mail. This step proves the plumbing works,
with no AI and no ability to change anything, so the risk is close to zero.

## Scope

**In scope**
- Project skeleton: `agent/`, `tools/`, `config/`, `tests/`, `README.md`.
- Sign in with Google (OAuth) and remember the sign-in locally.
- Three read-only operations: search emails, read one email, read one thread.
- A small command-line tool so Sahar can try them by hand.
- Action logging to `actions.log`.

**Out of scope** (later steps)
- Any AI / Claude call (step 2).
- Sending, labelling, trashing, or any other change to the mailbox (steps 3+).
- Attachments (later step).

## User stories and acceptance criteria

### US-1: Sign in once (priority P1)
*As a user, I want to sign in to my test Gmail account once, so that I don't
have to sign in every time I run the app.*

- **AC-1.1** Given no saved sign-in, when I run `python -m agent.cli auth`,
  then a browser opens on Google's consent screen that asks **only** for
  permission to *read* email.
- **AC-1.2** Given I approved, then a token is saved to a local file and the
  command prints `Signed in as <email>`.
- **AC-1.3** Given a saved sign-in, when I run any command again, then no
  browser opens.
- **AC-1.4** Given the saved token expired but can be refreshed, then it is
  refreshed silently.
- **AC-1.5** Given the token is revoked or invalid, then the app tells me to run
  `auth` again (it does not crash with a stack trace).
- **AC-1.6** `git status` never shows the token file, `credentials.json` or `.env`.

### US-2: Search with Gmail syntax (P1)
*As a user, I want to search with the same syntax as the Gmail search box.*

- **AC-2.1** `search "from:alice is:unread newer_than:7d"` returns at most N
  results (default 10, max 50), each with: message ID, thread ID, date, from,
  subject, a short snippet.
- **AC-2.2** A query with no results prints `No emails found.`
- **AC-2.3** An invalid query shows Gmail's error message in plain words.

### US-3: Read one email (P1)
*As a user, I want to read a full email by its ID.*

- **AC-3.1** `read <message_id>` shows from, to, cc, date, subject, labels, the
  plain-text body, and the names of any attachments (not their content).
- **AC-3.2** HTML-only emails are converted to readable plain text.
- **AC-3.3** Very long bodies are cut at a set limit (default 20,000 characters)
  with a note `[truncated]`.
- **AC-3.4** The body is wrapped in `<untrusted_email>` delimiters in the data
  returned by the tool (Constitution Article II).
- **AC-3.5** An unknown ID prints `Email not found.`

### US-4: Read a whole thread (P2)
*As a user, I want to see every message of a conversation in order.*

- **AC-4.1** `thread <thread_id>` lists the messages oldest first, each with the
  same fields as US-3.
- **AC-4.2** Large threads are capped (default 25 messages) with a note.

### US-5: Every action is logged (P2)
- **AC-5.1** Each command adds one line to `actions.log` with timestamp, tool
  name, arguments and outcome.
- **AC-5.2** No email body text, token or key appears in the log.

### US-6: Reading never changes the mailbox (P1)
- **AC-6.1** After reading an unread email, it is **still unread** in Gmail.
  (The `gmail.readonly` scope guarantees this; we verify it by hand.)

## Non-functional requirements
- Python 3.11 or later.
- Works on macOS, Linux and Windows.
- All Gmail calls go through one module, so tests can mock it.

## Clarifications

### Session 2026-12-21
- Q: Default number of search results? → A: 10 (max 50).
- Q: CLI output format? → A: Plain lines, one result per line.
- Q: Python package manager? → A: uv (`uv sync`, `uv run`).

### Session 2026-12-22 (confirmed by Sahar)
- Q: Max body length? → A: 20,000 characters, then `[truncated]`.
- Q: Max messages per thread? → A: 25.
- Q: Max search results? → A: 50 (default 10).
- Q: Python version? → A: 3.11 or newer.
- Q: Where do secrets live? → A: git-ignored `secrets/` (`credentials.json`, `token.json`).
- Q: `actions.log` format? → A: one JSON line per action.
