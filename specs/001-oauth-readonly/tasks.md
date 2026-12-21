# Tasks 001: OAuth and read-only search/read

**Plan:** [plan.md](plan.md) · `[P]` = can be done in parallel with the task above.
Each task ends with something you can run or test.

## Phase 0: Sahar's setup (blocking, by hand)
- [ ] T000 Finish every item in [setup-checklist.md](setup-checklist.md).

## Phase 1: Skeleton
- [ ] T001 Create folders `agent/ tools/ config/ tests/ secrets/` with `__init__.py` files.
- [ ] T002 Add `.gitignore` (`.env`, `secrets/`, `*.json` in `secrets/`, `actions.log`, `.venv/`, `__pycache__/`). **Check:** `git status` is clean after creating a dummy `secrets/token.json`.
- [ ] T003 Add `pyproject.toml` with deps from the plan; `uv sync`. **Check:** `uv run python -c "import googleapiclient"`.
- [ ] T004 [P] Add `.env.example` and `config/settings.py`. **Check:** unit test reads defaults.

## Phase 2: Logging and parsing (pure code, test first)
- [ ] T005 Write `tests/test_action_log.py`, then `tools/action_log.py`. Covers US-5.
- [ ] T006 [P] Save JSON fixtures in `tests/fixtures/`: plain, HTML-only, multipart/alternative, nested with attachment, long body, thread of 3.
- [ ] T007 Write `tests/test_parsing.py`, then `tools/parsing.py` (decode, HTML→text, truncate, wrap, escape). Covers AC-3.2, 3.3, 3.4.

## Phase 3: OAuth
- [ ] T008 `tools/gmail_client.py`: load / refresh / sign in / save token (0600) / scope mismatch → re-auth. Covers US-1.
- [ ] T009 `agent/cli.py auth` command printing `Signed in as <email>` (via `users.getProfile`). **Check:** AC-1.1 to 1.3 by hand.
- [ ] T010 Friendly errors for missing `credentials.json` and `RefreshError`. Covers AC-1.5.

## Phase 4: Read tools (test first with the fake service)
- [ ] T011 `tests/conftest.py`: `FakeGmailService` that serves the fixtures.
- [ ] T012 `search_emails` + tests (limit, empty, invalid query). Covers US-2.
- [ ] T013 `read_email` + tests (all fixture types, 404). Covers US-3.
- [ ] T014 `read_thread` + tests (order, cap). Covers US-4.
- [ ] T015 Make sure each tool logs one line; test that no body text is logged.

## Phase 5: CLI
- [ ] T016 `search`, `read`, `thread` sub-commands in `agent/cli.py`.
- [ ] T017 [P] Output as plain lines, one result per line (decided 2026-12-21).

## Phase 6: Docs and verification
- [ ] T018 README: "Step 1 quick start" (install, auth, three example commands).
- [ ] T019 `pytest` green; `ruff check` clean.
- [ ] T020 **Sahar's manual acceptance run** on the test account:
  - [ ] AC-1.1 consent screen asks only to read email
  - [ ] AC-1.2 / 1.3 sign in once, no browser the second time
  - [ ] AC-1.6 `git status` shows no secrets
  - [ ] AC-2.1 / 2.2 / 2.3 search works, empty, invalid
  - [ ] AC-3.1 / 3.2 / 3.5 read plain, HTML, unknown ID
  - [ ] AC-4.1 thread in order
  - [ ] AC-5.1 / 5.2 `actions.log` lines, no bodies
  - [ ] AC-6.1 an unread email stays unread
- [ ] T021 Sahar marks step 1 **accepted** in `docs/sdd-workflow.md`. Then run `/speckit-specify` for step 002.
