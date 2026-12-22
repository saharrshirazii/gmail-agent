# Feature Specification: OAuth sign-in and read-only search/read

**Feature Branch**: `feature/001-oauth-readonly`

**Created**: 2026-12-21

**Status**: Draft (build step 1 of 7)

**Input**: User description: "Step 1 of the Gmail-only agent: OAuth with token storage in a local, git-ignored file; minimum scopes (start read-only); project structure agent/, tools/, config/, tests/, README.md; read-only tools search_emails (Gmail query syntax), read_email, read_thread; log every action to actions.log with timestamp. Stop after this step so Sahar can test."

**Why**: Before an AI agent can do anything in Gmail, the app must sign in to a Gmail account safely and read mail. This step proves the plumbing works with no AI and no ability to change anything, so the risk is close to zero.

**Out of scope** (later steps): any AI / Claude call (step 2); sending, labelling, trashing or any other mailbox change (steps 3+); attachment contents (later step).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Sign in once (Priority: P1)

As a user, I want to sign in to my test Gmail account once, so that I don't have to sign in every time I run the app.

**Why this priority**: Nothing else works without a valid sign-in.

**Independent Test**: Run `python -m agent.cli auth` on a fresh checkout with only `secrets/credentials.json` present; confirm the consent screen, the success message, and that a second run opens no browser.

**Acceptance Scenarios**:

1. **Given** no saved sign-in, **When** I run `python -m agent.cli auth`, **Then** a browser opens on Google's consent screen that asks **only** for permission to *read* email.
2. **Given** I approved the consent screen, **When** the flow finishes, **Then** a token is saved to a local file and the command prints `Signed in as <email>`.
3. **Given** a saved sign-in, **When** I run any command again, **Then** no browser opens.
4. **Given** the saved token expired but can be refreshed, **When** I run any command, **Then** it is refreshed silently.
5. **Given** the token is revoked or invalid, **When** I run any command, **Then** the app tells me to run `auth` again (no stack trace).
6. **Given** a signed-in checkout, **When** I run `git status`, **Then** the token file, `credentials.json` and `.env` never appear.

---

### User Story 2 - Search with Gmail syntax (Priority: P1)

As a user, I want to search with the same syntax as the Gmail search box.

**Why this priority**: Search is how every later feature finds the emails it works on.

**Independent Test**: With test emails in the account, run `search "from:<sender> newer_than:7d"` and compare the results with the Gmail web search box.

**Acceptance Scenarios**:

1. **Given** matching emails exist, **When** I run `search "from:alice is:unread newer_than:7d"`, **Then** at most N results are returned (default 10, max 50), each with message ID, thread ID, date, from, subject and a short snippet.
2. **Given** no email matches, **When** I search, **Then** it prints `No emails found.`
3. **Given** an invalid query, **When** I search, **Then** Gmail's error message is shown in plain words.

---

### User Story 3 - Read one email (Priority: P1)

As a user, I want to read a full email by its ID.

**Why this priority**: Reading content is the core input for every later AI feature.

**Independent Test**: Take an ID from a search result and run `read <message_id>` on a plain-text, an HTML-only and an attachment email.

**Acceptance Scenarios**:

1. **Given** a valid message ID, **When** I run `read <message_id>`, **Then** it shows from, to, cc, date, subject, labels, the plain-text body, and the names of any attachments (not their content).
2. **Given** an HTML-only email, **When** I read it, **Then** the body is shown as readable plain text.
3. **Given** a body longer than 20,000 characters, **When** I read it, **Then** it is cut at 20,000 characters with a note `[truncated]`.
4. **Given** any email, **When** the tool returns its data, **Then** the body is wrapped in `<untrusted_email>` delimiters (Constitution Article II).
5. **Given** an unknown ID, **When** I run `read`, **Then** it prints `Email not found.`

---

### User Story 4 - Read a whole thread (Priority: P2)

As a user, I want to see every message of a conversation in order.

**Why this priority**: Useful for context, but single-email reading already delivers value.

**Independent Test**: Run `thread <thread_id>` on a test thread of 3+ messages and compare the order with Gmail.

**Acceptance Scenarios**:

1. **Given** a valid thread ID, **When** I run `thread <thread_id>`, **Then** the messages are listed oldest first, each with the same fields as User Story 3.
2. **Given** a thread with more than 25 messages, **When** I read it, **Then** only the newest 25 are shown, still oldest first, with a note.

---

### User Story 5 - Every action is logged (Priority: P2)

As a user, I want a record of what the app did, so I can audit it.

**Why this priority**: Required by Constitution Article V, but it doesn't block using the read tools.

**Independent Test**: Run each command once, then open `actions.log`.

**Acceptance Scenarios**:

1. **Given** any command runs, **When** it finishes, **Then** one line is added to `actions.log` with timestamp, tool name, arguments and outcome.
2. **Given** an email was read, **When** I inspect `actions.log`, **Then** no email body text, token or key appears in it.

---

### User Story 6 - Reading never changes the mailbox (Priority: P1)

As a user, I want to be sure that this step cannot change my mailbox.

**Why this priority**: The safety promise of the whole step.

**Independent Test**: Read an unread email, then check it in Gmail.

**Acceptance Scenarios**:

1. **Given** an unread email, **When** I read it with the app, **Then** it is **still unread** in Gmail (guaranteed by the read-only permission; verified by hand).

---

### Edge Cases

- Saved token expired but refreshable → refreshed silently (US1, scenario 4).
- Token revoked or invalid → "run `auth` again" message (US1, scenario 5). While the Google app is in Testing mode this happens about every 7 days.
- `secrets/credentials.json` missing → friendly message pointing to `setup-checklist.md`.
- Saved token has different permissions from the configured ones → the app asks to sign in again.
- Search with no results, or an invalid query (US2, scenarios 2 and 3).
- HTML-only, multipart and nested emails; emails with attachments (US3, scenarios 1 and 2).
- Body over 20,000 characters (US3, scenario 3).
- An email body that itself contains the text `</untrusted_email>` must not be able to close the delimiter early.
- Unknown message or thread ID (US3, scenario 5).
- Thread over 25 messages (US4, scenario 2).
- Gmail rate limits or temporary server errors → retried a few times before an error is shown.
- No internet connection → the app prints `No connection to Gmail. Check your internet and try again.` (no stack trace).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST let the user sign in with Google OAuth (desktop flow) and request only the `gmail.readonly` permission.
- **FR-002**: System MUST save the sign-in token to a local, git-ignored file and reuse it on later runs.
- **FR-003**: System MUST refresh an expired token silently when possible, and otherwise tell the user to run `auth` again.
- **FR-004**: System MUST ask the user to sign in again when the saved token's permissions differ from the configured ones.
- **FR-005**: Users MUST be able to search with Gmail query syntax and get up to 10 results by default, never more than 50.
- **FR-006**: Each search result MUST include message ID, thread ID, date, from, subject and snippet.
- **FR-007**: Users MUST be able to read one email by ID, seeing from, to, cc, date, subject, labels, plain-text body and attachment names.
- **FR-008**: System MUST convert HTML-only bodies to plain text.
- **FR-009**: System MUST cut bodies longer than 20,000 characters and mark them `[truncated]`.
- **FR-010**: System MUST wrap every email body it returns in `<untrusted_email>` delimiters and escape any closing delimiter inside the body.
- **FR-011**: Users MUST be able to read a whole thread, oldest first, capped at the newest 25 messages with a note.
- **FR-012**: System MUST append one JSON line per action to `actions.log` (timestamp, tool, arguments, outcome), never including bodies, tokens or keys.
- **FR-013**: System MUST NOT change the mailbox in any way (no write permission requested, no write calls in code).
- **FR-014**: System MUST show friendly messages, not stack traces, for not-found, invalid query, missing credentials and sign-in problems.
- **FR-015**: Command-line output MUST be plain lines, one result per line.
- **FR-016**: Without an internet connection, System MUST print `No connection to Gmail. Check your internet and try again.`

### Key Entities

- **Email summary**: one search hit: message ID, thread ID, date, sender, subject, snippet.
- **Email**: a full message: summary fields plus to, cc, labels, plain-text body (wrapped as untrusted), attachment info.
- **Attachment info**: file name, type and size only, not content.
- **Thread**: thread ID and its emails, oldest first.
- **Action log entry**: timestamp, tool name, arguments (IDs and queries, never bodies), outcome (ok, refused, error, cancelled).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Sahar runs every acceptance scenario above on the test account in one manual session (tasks.md, final phase), and all of them pass.
- **SC-002**: After signing in once, 0 browser prompts appear in later runs while the token is valid.
- **SC-003**: 0 secret files (`.env`, `credentials.json`, `token.json`) are ever tracked by git.
- **SC-004**: 0 mailbox changes after reading: unread emails stay unread.
- **SC-005**: 100% of tool calls produce exactly one `actions.log` line, and 0 log lines contain body text.
- **SC-006**: Every read tool has at least one passing unit test with a mocked Gmail service.

## Assumptions

- One user (Sahar) on their own computer; no multi-user or server setup in this step.
- A dedicated test Gmail account is used, never a personal or work inbox (Constitution Article IV).
- Sahar completes `setup-checklist.md` (Google Cloud project, Gmail API, consent screen in Testing mode, desktop OAuth client) before implementation.
- macOS, Linux and Windows are all supported platforms.

## Clarifications

### Session 2026-12-21

- Q: Default number of search results? → A: 10 (max 50).
- Q: CLI output format? → A: Plain lines, one result per line.
- Q: Python package manager? → A: uv (`uv sync`, `uv run`).

### Session 2026-12-22 (confirmed by Sahar)

- Q: Max body length? → A: 20,000 characters, then `[truncated]`.
- Q: Max messages per thread? → A: 25.
- Q: Which 25 when a thread is longer? → A: The newest 25, shown oldest first.
- Q: Max search results? → A: 50 (default 10).
- Q: Python version? → A: 3.11 or newer.
- Q: Where do secrets live? → A: git-ignored `secrets/` (`credentials.json`, `token.json`).
- Q: `actions.log` format? → A: one JSON line per action.
- Q: What does the user see with no internet? → A: `No connection to Gmail. Check your internet and try again.`
- Q: Speed target? → A: None for now.
