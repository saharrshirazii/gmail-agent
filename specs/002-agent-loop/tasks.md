---

description: "Task list for build step 2: agent loop and system prompt"
---

# Tasks: Chat with an agent that can only read Gmail

**Input**: Design documents from `/specs/002-agent-loop/`

**Prerequisites**: spec.md and plan.md, approved by Sahar

**Tests**: Included (Constitution Article VI.3). Write each test first and see it fail. All automatic tests are free and need no key.

**Format**: `[ID] [P?] [Story] Description`. **[P]** = can run in parallel. **[Story]** = user story in spec.md.

---

## Phase 0: Decisions and setup by Sahar (blocking)

- [ ] T000 Answer Q1 to Q6 in spec.md and approve the spec, plan and tasks. **No code before this.**
- [ ] T001 Put the answers in spec.md and plan.md and remove the `[Q…]` marks. If Q6 = A, amend the constitution to 1.2.0
- [ ] T002 Create the API key and put it in `.env` (`quickstart.md`, part 1). Needed only for T027

---

## Phase 1: Setup

- [ ] T003 Add `claude-agent-sdk` with `uv add`. **Check:** `uv run python -c "import claude_agent_sdk"` and the 96 step 1 tests still pass
- [ ] T004 [P] Add the new settings to `.env.example`

---

## Phase 2: Foundation (blocks all stories)

- [ ] T005 Test then implement the new settings in `config/settings.py`: key, model, spend limit, result limit. Test that the key is not in `repr(settings)`
- [ ] T006 Write `tests/fake_claude.py`: a localhost server that plays scripted replies and records each request

---

## Phase 3: User Story 4 - Emails can't give orders (P1)

First, because no email may reach an AI before it is marked.

- [ ] T007 [P] [US4] Tests in `tests/test_gmail_tools.py`: sender, subject, preview, recipients and attachment names are inside the untrusted block; a subject containing `</untrusted_email>` can't close it (FR-013, FR-014)
- [ ] T008 [US4] Implement the text for search results, emails and conversations in `agent/gmail_tools.py`
- [ ] T009 [US4] Test then implement the 100,000 character limit: oldest emails dropped first, newest always kept, the note is outside the block (FR-020)

---

## Phase 4: User Story 3 - Only Gmail (P1)

- [ ] T010 [P] [US3] Tests in `tests/test_agent_isolation.py`, on the recorded requests: exactly 3 tools; a forced `Bash` call doesn't run; `@file` and `/help` stay plain text; a `CLAUDE.md` and other tool servers on the computer are ignored; the step 1 read-only guard still passes (FR-008, FR-011, FR-024)
- [ ] T011 [US3] Implement the 3 tool wrappers, the lock and the error results in `agent/gmail_tools.py`
- [ ] T012 [US3] Write `SYSTEM_PROMPT` in `agent/prompt.py`, and test that it has the required sentence from Constitution Article I.3 (FR-004, FR-005, FR-009, FR-010, FR-012, FR-015 to FR-017; behaviour is checked live in T027)
- [ ] T013 [US3] Implement the agent options in `agent/chat.py` until T010 passes

---

## Phase 5: User Stories 1 and 2 - Ask and follow up (P1) 🎯 MVP

- [ ] T014 [P] [US1] Tests in `tests/test_chat.py`: question → search → read → answer; empty line is ignored; `exit`, `quit` and Ctrl+D leave; control characters are removed (FR-001, FR-002)
- [ ] T015 [P] [US2] Test that the second question is sent together with the first one and its answer (FR-003)
- [ ] T016 [US1] Implement the chat loop and progress lines in `agent/chat.py`, and the `chat` command in `agent/cli.py` (FR-006, FR-007)

**Checkpoint**: a full chat works against the fake API.

---

## Phase 6: User Story 6 - It always stops (P2)

- [ ] T017 [P] [US6] Tests: a fake Claude that never stops gets exactly 15 steps, the message appears and the next question works; the spend limit ends the chat (FR-018, FR-019)
- [ ] T018 [US6] Test then implement Ctrl+C during an answer, on a real terminal process
- [ ] T019 [US6] Implement the messages for both limits

---

## Phase 7: User Story 7 - Same safety as step 1 (P2)

- [ ] T020 [P] [US7] Tests: one log line per tool call; `refused` for an unknown tool; no chat text, email text or key in the log (FR-021)
- [ ] T021 [P] [US7] Test that no file with email or chat text is left in the home, temporary or project folder (FR-022)
- [ ] T022 [US7] Implement the `refused` log line and the clean-up of the temporary folder

---

## Phase 8: Polish

- [ ] T023 [P] Test then implement each error message in plan.md (key, credit, model, internet, busy, declined) (FR-025)
- [ ] T024 [P] Test that a missing API key stops the chat, also when the computer has another Claude sign-in (FR-023)
- [ ] T025 [P] Update `README.md`: what step 2 does, `chat` example, cost, what is sent to Anthropic
- [ ] T026 `uv run pytest` green and `uv run ruff check` clean
- [ ] T027 **Sahar's live test** with `quickstart.md`, on the test account:
  - [ ] US1 and US2: 5 real questions, 1 follow-up (SC-001)
  - [ ] US3: 5 off-topic requests (SC-002)
  - [ ] US4: 3 prompt-injection emails (SC-003)
  - [ ] US5: the two-Annas question
  - [ ] US6: Ctrl+C during an answer
  - [ ] US7: `actions.log`, and unread stays unread (SC-006, SC-007)
- [ ] T028 Adjust the system prompt if a live test fails, and run the failed test again. Put the real cost per question in plan.md
- [ ] T029 Open the pull request into `dev` after Sahar agrees. Sahar marks step 2 **accepted** in `docs/sdd-workflow.md`. Stop.

---

## Dependencies & Execution Order

- **Phase 0 → 1 → 2** in order. Then **US4 → US3 → US1/US2**, because each one uses the one before.
- **US6, US7 and Polish** come after the MVP.
- **US5** (asking when unclear) has no code of its own. It is in the system prompt (T012) and is tested live (T027).
