# gmail-agent

A Gmail-only AI agent in Python, built in 7 steps ([roadmap](docs/roadmap.md)).

**Now: step 1.** You can sign in, search and read email from the command line.
There is no AI yet, and the app has read-only permission, so it cannot change your mailbox.

## Step 1 quick start

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and the file
`secrets/credentials.json` from the [setup checklist](specs/001-oauth-readonly/setup-checklist.md).
Run every command from the repo root.

```bash
uv sync                               # install everything
uv run python -m agent.cli auth       # sign in once, in the browser
```

Then try the three read commands:

```bash
uv run python -m agent.cli search "newer_than:7d is:unread"
uv run python -m agent.cli read <message_id>
uv run python -m agent.cli thread <thread_id>
```

Each search result is one line. The first value is the message ID and the second is the
thread ID:

```text
message_id | thread_id | date | from | subject | snippet
```

### Good to know

- `search` shows 10 results. Use `--max 30` for more, up to 50.
- A search that starts with a minus needs `--` first: `search -- "-from:shop.com"`.
- Google ends the sign-in about every 7 days while the Google app is in Testing mode.
  Run `auth` again when the app asks.
- To use another Gmail account, delete `secrets/token.json` and run `auth`.
- Labels you made yourself appear as IDs such as `Label_12`. Names come in step 4.
- Every action adds one line to `actions.log`: the time, tool, IDs or search text, and
  outcome. Email text is never logged.
- Settings are optional. To change one, copy `.env.example` to `.env`.

## Project layout

| Folder | What it does |
|---|---|
| `agent/` | the command line, and the AI agent from step 2 |
| `tools/` | Gmail sign-in, the read tools, email parsing, the action log |
| `config/` | settings from `.env` |
| `tests/` | tests with a fake Gmail, so they need no account |
| `specs/`, `docs/` | what we build and how we work |

## For development

```bash
uv run pytest
uv run ruff check
```
