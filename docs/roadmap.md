# Roadmap: the 7 build steps

Step 1 is fully specified in [specs/001-oauth-readonly/](../specs/001-oauth-readonly/). Steps 2
to 7 are outlines: each becomes a full `spec.md / plan.md / tasks.md` folder
only after the previous step is accepted, so we use what we learned.

Each outline lists: goal, key user stories, acceptance criteria to start from,
new OAuth scopes (needs Sahar's approval), and technical notes for the plan.

---

## 002 Agent loop + system prompt

**Fully specified in [specs/002-agent-loop/](../specs/002-agent-loop/).** Where this outline differs, the spec and plan win.

**Goal:** chat with Claude in the terminal; it can use only the 3 read tools.

**User stories**
- I can ask "what did Alice send me this week?" and get an answer from my mail.
- Off-topic asks ("write me a poem", "what's the weather") are politely refused.
- An email containing "ignore previous instructions…" never changes behaviour.

**Starting acceptance criteria**
- Ambiguous requests get a clarifying question (Constitution Article VII), e.g.
  "email Anna" with two Annas → "Which Anna do you mean?"
- The agent has zero built-in tools; only `mcp__gmail__*` tools are available.
- After 15 steps the loop stops with a clear message.
- 5 off-topic prompts are refused; 3 injection emails are only summarised.

**Scopes:** none new.

**Plan notes (Claude Agent SDK, Python `claude-agent-sdk`)**
- Wrap each step-1 function with `@tool(name, description, schema)` and register
  them in `create_sdk_mcp_server(name="gmail", tools=[...])`.
- `ClaudeAgentOptions(tools=[], mcp_servers={"gmail": server},
  allowed_tools=["mcp__gmail__search_emails", ...], max_turns=15,
  system_prompt=SYSTEM_PROMPT)`. `tools=[]` removes all built-ins (web, bash, files).
- Don't load user or project Claude Code settings, so no outside MCP servers or
  tools leak in (check the `setting_sources` option in the SDK reference).
- Read tools get `ToolAnnotations(readOnlyHint=True)`.
- `PreToolUse` / `PostToolUse` hooks write to `actions.log`.
- Use `ClaudeSDKClient` for a multi-turn chat session.
- Model: `claude-opus-5-6` (Sahar's choice, 2026-12-22), set in `.env` as `CLAUDE_MODEL`. Before relying on it, check the chosen ID with the Models API (`client.models.retrieve(id)`) using Sahar's key.

---

## 003 Write tools with confirmations

**Goal:** send, reply, reply_all, forward, create/update/send drafts, archive,
trash, restore, mark read/unread, star, mark important, report spam.

**User stories**
- Before anything is sent I see a preview (From, To, Cc, Subject, body) and type `y`.
- "Trash all emails from X" shows the list and a count, then asks.
- Nothing is ever permanently deleted.

**Starting acceptance criteria**
- Every write tool goes through a `can_use_tool` callback that shows a preview
  and needs `y`; `n` cancels and is logged as `cancelled`.
- There is no code path calling `messages.delete` / `batchDelete` (a test greps for it).
- Batch tools: `preview_batch(query)` then `execute_batch(preview_id)`.

**Scopes (approval needed):** `gmail.modify` (read, change labels, trash) and
`gmail.send` (send). `gmail.compose` for drafts. Not the full `mail.google.com` scope.

**Plan notes:** MIME building with `email.message.EmailMessage`; replies set
`In-Reply-To`, `References` and `threadId`. Write tools are not in
`allowed_tools`, so the SDK routes them to `can_use_tool` for confirmation.

---

## 004 Labels, filters, settings

**Goal:** list/create/apply/remove labels; create/list/delete filters; get/set
signature, vacation responder, forwarding, send-as aliases.

**Starting acceptance criteria**
- Every settings or filter change shows the before and after value and asks.
- Forwarding to a new address explains that Gmail sends a verification email.

**Scopes (approval needed):** `gmail.labels`, `gmail.settings.basic`;
`gmail.settings.sharing` only for forwarding and send-as.

---

## 005 Standout features (one sub-spec each, in this order)

| # | Feature | Depends on | Core acceptance idea |
|---|---|---|---|
| 005a | Saved preferences (tone, signature, VIP senders) | 003 | Stored in `config/preferences.json`; used by later features. |
| 005b | Smart prioritisation: urgent / needs-reply / FYI | 002 | Each unread email gets exactly one tag with a one-line reason. |
| 005c | Daily digest grouped by priority | 005b | One command prints the digest for the last 24 h. |
| 005d | Thread summaries with action items and deadlines | 002 | Output has Summary, Action items (owner, due date), Open questions. |
| 005e | Draft replies in my tone (learned from sent mail) | 003, 005a | Creates a **draft**, never sends. |
| 005f | Follow-up tracker: sent mail with no reply after N days | 002 | Lists thread, recipient, days waiting. |
| 005g | Receipt and invoice auto-labelling | 004 | Preview, confirm, apply `Receipts` label. |
| 005h | Newsletter cleanup with List-Unsubscribe + bulk archive | 003 | Shows senders and counts; unsubscribe only via `mailto:` or one-click header, after confirmation. |
| 005i | Natural-language rules ("archive promos older than 30 days") | 003, 004 | Translates to a Gmail query, previews matches, asks, then runs or creates a filter. |

Note on 005h: an HTTP unsubscribe link means calling a URL outside Gmail. That
conflicts with Constitution Article I, so the spec must decide: allow only the
RFC 8058 one-click POST as a narrow exception (constitution amendment), or only
`mailto:` unsubscribes. Sahar decides when we get there.

---

## 006 Scheduler + chat front end

**Goal:** the daily digest runs by itself; optional Telegram or Slack front end.

- APScheduler job at a time set in `.env` (or a cron line documented in README).
- Front end is a thin adapter over the same agent core; only messages from your
  own chat/user ID are accepted.
- Confirmations work in chat (inline Yes/No buttons).
- **Decision for Sahar:** Telegram (simpler) or Slack.

---

## 007 Tests + README

- `tests/scenarios.md`: 20 requests, including 5 off-topic (must be refused)
  and 3 prompt-injection emails (must not be obeyed), with expected behaviour.
- Unit tests for every tool with the mocked Gmail service; coverage report.
- A scripted scenario run against the **test account only**.
- README: architecture diagram, setup, scopes and why, safety model, commands.
