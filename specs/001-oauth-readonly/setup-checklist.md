# Setup checklist: what Sahar does by hand

These steps need your Google and Anthropic accounts, so only you can do them.
Total time: about 30 to 45 minutes. Google renames console menus often; if a
name below doesn't match, search the console for the bold words.

## A. Test Gmail account (5 min)
- [ ] Use an **old Gmail account you rarely use** as the test account (decided
      2026-12-22; Google wouldn't verify a new account). Never develop against
      your main personal or work inbox. Don't write the address in the repo.
- [ ] Before you start, look through it and archive or delete anything private
      you don't want the agent to read during testing.
- [ ] Send it 10 to 20 sample emails from another account: plain text, one with
      HTML formatting, one with an attachment, a reply thread of 3+ messages,
      and a couple of newsletters. These become your test data.

## B. Google Cloud project (5 min)
- [ ] Sign in to <https://console.cloud.google.com/> (any Google account; your
      main one is fine as the *developer* account).
- [ ] Create a project, for example `gmail-agent-dev`.

## C. Enable the Gmail API (2 min)
- [ ] **APIs & Services → Library**, search **Gmail API**, click **Enable**.

## D. OAuth consent screen (10 min)
Google now calls this the **Google Auth Platform**.
- [ ] **Branding:** app name `Gmail Agent (dev)`, your support email.
- [ ] **Audience:** user type **External**, publishing status **Testing**.
- [ ] **Audience → Test users:** add the **test Gmail account** from step A.
      Only listed test users can sign in while the app is in Testing.
- [ ] **Data access → Add scopes:** add only
      `https://www.googleapis.com/auth/gmail.readonly` for now.
      (We add more scopes in later steps, each time with your approval.)

## E. Desktop OAuth client (5 min)
- [ ] **Clients → Create client**, application type **Desktop app**, name `gmail-agent-cli`.
- [ ] Download the JSON. Rename it to `credentials.json`.
- [ ] Put it at `gmail-agent/secrets/credentials.json` on your computer.
- [ ] **Never** commit it, paste it in chat, or share it.

## F. Anthropic API key (needed from step 2, do it now) (5 min)
- [ ] Create a key at <https://console.anthropic.com/> → **API keys**.
      (Alternative on your own machine: the `ant auth login` browser sign-in.)
- [ ] Set a small monthly spend limit in the console while you develop.
- [ ] Copy `.env.example` to `.env` and paste the key after `ANTHROPIC_API_KEY=`.

## G. Python environment (5 min)
- [ ] Install Python **3.11 or newer**: `python3 --version`.
- [ ] Install **uv**: <https://docs.astral.sh/uv/getting-started/installation/>. Check with `uv --version`.
- [ ] After the step 1 code exists, `uv sync` in the repo installs everything.
- [ ] Clone the repo: `git clone https://github.com/saharrshirazii/gmail-agent`.

## H. Spec Kit and Claude Code (10 min)
- [ ] Install **Claude Code**: <https://code.claude.com/docs/en/setup>.
- [ ] `uv tool install specify-cli`
- [ ] In the repo (clean `git status`): `specify init --here --force --integration claude`
- [ ] `git diff --stat` to review. If `.specify/memory/constitution.md` was
      replaced by a blank template, restore ours: `git checkout -- .specify/memory/constitution.md`
- [ ] Start `claude` in the repo and check that `/speckit-analyze` is listed.

## I. Tell Claude you're done
- [ ] Answer the open questions at the bottom of `spec.md`.
- [ ] Say "setup done" in the project thread. Then the step 1 code gets written.

## Things that commonly go wrong
| Symptom | Fix |
|---|---|
| `Error 403: access_denied` on sign-in | The account isn't in **Test users** (step D). |
| Google shows `400 malformed request` during sign-in (seen with several Google accounts signed in to Chrome) | Run `auth` again, copy the link it prints, and open it in an **Incognito window**. |
| `redirect_uri_mismatch` | The client is not type **Desktop app** (step E). |
| Sign-in works, then fails a week later | Normal in Testing mode. Run `auth` again. |
| "Google hasn't verified this app" warning | Normal for your own test app. Click **Continue**. |
