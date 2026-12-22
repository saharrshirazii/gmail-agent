---

description: "Task list for build step 1: OAuth sign-in and read-only search/read"
---

# Tasks: OAuth sign-in and read-only search/read

**Input**: Design documents from `/specs/001-oauth-readonly/`

**Prerequisites**: plan.md (required), spec.md (required for user stories)

**Tests**: Included. The spec requires a passing unit test for every read tool (SC-006), and the constitution requires tests before a step is accepted (Article VI.3). Write each test first and see it fail.

**Organization**: Tasks are grouped by user story so each story can be implemented and tested on its own.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1 to US6)

## Path Conventions

Single project at the repository root: `agent/`, `tools/`, `config/`, `tests/` (see plan.md, Project Structure).

---

## Phase 0: Manual setup by Sahar (blocking)

- [x] T000 Finish every item in `specs/001-oauth-readonly/setup-checklist.md`

---

## Phase 1: Setup (Shared Infrastructure)

- [x] T001 Create `agent/`, `tools/`, `config/`, `tests/`, `tests/fixtures/` with `__init__.py` files
- [x] T002 Add root `.gitignore` (`.env`, `secrets/`, `credentials.json`, `token.json`, `actions.log`, `.venv/`, caches). Done in PR 1.
- [x] T003 Add `pyproject.toml` with the dependencies from plan.md and run `uv sync`. **Check:** `uv run python -c "import googleapiclient"`
- [x] T004 [P] Add `.env.example` with every setting from plan.md, no secrets
- [x] T005 [P] Configure `ruff` and `pytest` in `pyproject.toml`

---

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [x] T006 Test then implement `config/settings.py` (loads `.env`, paths, limits, scopes) in `tests/test_settings.py`
- [x] T007 [P] Save Gmail API JSON fixtures in `tests/fixtures/`: plain, HTML-only, multipart/alternative, nested with attachment, long body, thread of 3, thread of 30
- [x] T008 Create `FakeGmailService` that serves the fixtures in `tests/conftest.py`
- [x] T009 Test then implement `tools/action_log.py` (append-only JSON lines) in `tests/test_action_log.py`

**Checkpoint**: settings, fixtures, fake service and logger ready.

---

## Phase 3: User Story 1 - Sign in once (Priority: P1) 🎯 MVP

**Goal**: sign in once with read-only permission and reuse the saved token.

**Independent Test**: `uv run python -m agent.cli auth` twice; only the first run opens a browser.

### Tests for User Story 1

- [x] T010 [P] [US1] Unit tests for token load, refresh, scope mismatch and `RefreshError` handling (Google auth objects mocked) in `tests/test_gmail_client.py`

### Implementation for User Story 1

- [x] T011 [US1] Implement load / refresh / sign in / save token (file mode 0600) / scope mismatch → sign in again in `tools/gmail_client.py` (FR-001 to FR-004)
- [x] T012 [US1] Friendly errors for missing `credentials.json` and `RefreshError` in `tools/gmail_client.py` (FR-014)
- [x] T013 [US1] `auth` command printing `Signed in as <email>` (via `users.getProfile`) in `agent/cli.py`

**Checkpoint** (covered by T031): Sahar verifies US1 scenarios 1 to 3 and 6 by hand.

---

## Phase 4: User Story 6 - Reading never changes the mailbox (Priority: P1)

**Goal**: guarantee that no code path can change the mailbox.

- [x] T014 [P] [US6] Test that `GMAIL_SCOPES` contains only `gmail.readonly`, and that no file in `tools/` or `agent/` calls `modify`, `trash`, `delete`, `send`, `batchModify` or `batchDelete`, in `tests/test_readonly_guard.py` (FR-013)

---

## Phase 5: User Story 2 - Search with Gmail syntax (Priority: P1)

**Goal**: search with Gmail query syntax.

**Independent Test**: `search "newer_than:7d"` matches the Gmail web search.

### Tests for User Story 2

- [x] T015 [P] [US2] Tests for default 10, max 50, empty result, invalid query (HTTP 400) in `tests/test_search.py`

### Implementation for User Story 2

- [x] T016 [US2] Implement `search_emails()` and the `EmailSummary` dataclass in `tools/gmail_read.py` (FR-005, FR-006)
- [x] T017 [US2] `search` command, plain lines, one result per line, in `agent/cli.py` (FR-015)

---

## Phase 6: User Story 3 - Read one email (Priority: P1)

**Goal**: read a full email by ID, safely wrapped.

**Independent Test**: `read <id>` on a plain-text, an HTML-only and an attachment email.

### Tests for User Story 3

- [x] T018 [P] [US3] Tests for base64url decode, HTML → text, truncation at 20,000, `<untrusted_email>` wrapping and closing-tag escaping in `tests/test_parsing.py`
- [x] T019 [P] [US3] Tests for every fixture type and 404 → `NotFoundError` in `tests/test_read_email.py`

### Implementation for User Story 3

- [x] T020 [US3] Implement MIME walking, decoding, HTML → text, truncation, wrapping and escaping in `tools/parsing.py` (FR-008 to FR-010)
- [x] T021 [US3] Implement `read_email()`, `Email` and `AttachmentInfo` in `tools/gmail_read.py` (FR-007)
- [x] T022 [US3] `read` command in `agent/cli.py`

---

## Phase 7: User Story 4 - Read a whole thread (Priority: P2)

**Goal**: show a conversation oldest first.

**Independent Test**: `thread <id>` on a 3-message test thread.

- [x] T023 [P] [US4] Tests for order and the 25-message cap in `tests/test_read_thread.py`
- [x] T024 [US4] Implement `read_thread()` and `Thread` in `tools/gmail_read.py` (FR-011)
- [x] T025 [US4] `thread` command in `agent/cli.py`

---

## Phase 8: User Story 5 - Every action is logged (Priority: P2)

**Goal**: one log line per tool call, never with body text.

- [x] T026 [P] [US5] Tests that each of `search_emails`, `read_email`, `read_thread` writes exactly one line and no body text in `tests/test_tool_logging.py` (FR-012)
- [x] T027 [US5] Call `action_log` from each tool in `tools/gmail_read.py`

---

## Phase 9: Polish & Cross-Cutting Concerns

- [x] T028 [P] "Step 1 quick start" in `README.md` (install, auth, three example commands)
- [x] T029 `uv run pytest` green and `uv run ruff check` clean
- [x] T030 [P] Test then implement the no-connection message (`No connection to Gmail. Check your internet and try again.`) for network errors in `tools/gmail_client.py` and `agent/cli.py` (FR-016)
- [x] T031 **Sahar's manual acceptance run** on the test account. Done 2026-12-22: sign-in, search, read, thread, `actions.log` and the no-connection message passed. The list below is the full script; its boxes stay open because the scenarios weren't recorded one by one:
  - [ ] US1 scenarios 1 to 6 (consent screen read-only, sign in once, refresh, invalid token, `git status` clean)
  - [ ] US2 scenarios 1 to 3 (search, empty, invalid)
  - [ ] US3 scenarios 1, 2 and 5 (plain, HTML, unknown ID)
  - [ ] US4 scenario 1 (thread in order)
  - [ ] US5 scenarios 1 and 2 (`actions.log` lines, no bodies)
  - [ ] US6 scenario 1 (unread stays unread)
- [x] T032 Sahar marks step 1 **accepted** in `docs/sdd-workflow.md`. Then run `/speckit-specify` for step 002.

---

## Dependencies & Execution Order

- **Phase 0 → Phase 1 → Phase 2** in order. Phase 2 blocks all user stories.
- **US1 (Phase 3)** comes first: the other stories need a signed-in Gmail service for manual testing, though their unit tests only need the fake service.
- **US6 (Phase 4)** can run any time after Phase 2.
- **US2, US3** after US1. **US4** reuses US3's parsing (T020). **US5** after US2 to US4.
- Within each story: tests first (they must fail), then implementation, then the CLI command.

## Implementation Strategy

1. Phases 0 to 3 give the MVP: a working read-only sign-in. Stop and check it.
2. Add US6, US2 and US3, checking each one.
3. Add US4 and US5, then Polish.
4. Stop after T032. Nothing from step 002 starts before Sahar accepts step 1.
