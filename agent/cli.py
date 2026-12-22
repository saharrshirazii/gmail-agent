"""Command line for step 1: sign in, search and read. No AI yet.

uv run python -m agent.cli auth
uv run python -m agent.cli search "from:alice is:unread newer_than:7d"
uv run python -m agent.cli read <message_id>
uv run python -m agent.cli thread <thread_id>
"""

import argparse
import logging
import sys
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from config.settings import ConfigError
from tools.action_log import log_action, logged_action
from tools.gmail_client import GmailAgentError, get_service, sign_in
from tools.gmail_read import Email, read_email, read_thread, search_emails


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command and return the exit code: 0 for success, 1 for an error."""
    if hasattr(sys.stdout, "reconfigure"):
        # Some Windows terminals can't show every character. Print "?" instead of crashing.
        sys.stdout.reconfigure(errors="replace")
    # Google's client prints a warning for every retry. The final error is enough.
    logging.getLogger("googleapiclient").setLevel(logging.ERROR)

    args = _build_parser().parse_args(argv)
    command: Callable[[argparse.Namespace], None] = args.command
    try:
        command(args)
    except (GmailAgentError, ConfigError) as error:
        print(error, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Cancelled.", file=sys.stderr)
        return 130
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m agent.cli", description="Search and read Gmail. Read-only."
    )
    commands = parser.add_subparsers(required=True)

    auth = commands.add_parser("auth", help="sign in to Gmail once")
    auth.set_defaults(command=_auth)

    search = commands.add_parser("search", help="search with Gmail syntax")
    search.add_argument("query", help='in quotes, for example "from:alice is:unread"')
    search.add_argument(
        "--max", type=_positive_int, help="how many results (default 10, never more than 50)"
    )
    search.set_defaults(command=_search)

    read = commands.add_parser("read", help="read one email")
    read.add_argument("message_id", help="the first ID in a search result")
    read.set_defaults(command=_read)

    thread = commands.add_parser("thread", help="read a whole conversation")
    thread.add_argument("thread_id", help="the second ID in a search result")
    thread.set_defaults(command=_thread)
    return parser


def _positive_int(text: str) -> int:
    if not text.isdecimal() or int(text) < 1:
        raise argparse.ArgumentTypeError("must be a whole number of at least 1")
    return int(text)


def _auth(args: argparse.Namespace) -> None:
    with logged_action("auth", {}):
        email_address = sign_in()
    print(f"Signed in as {email_address}")


def _search(args: argparse.Namespace) -> None:
    service = _service_for("search_emails", {"query": args.query})
    results = search_emails(service, args.query, args.max)
    if not results:
        print("No emails found.")
    for email in results:
        fields = (
            email.id, email.thread_id, email.date, email.sender, email.subject, email.snippet,
        )  # fmt: skip
        print(" | ".join(fields))


def _read(args: argparse.Namespace) -> None:
    service = _service_for("read_email", {"message_id": args.message_id})
    _print_email(read_email(service, args.message_id))


def _thread(args: argparse.Namespace) -> None:
    service = _service_for("read_thread", {"thread_id": args.thread_id})
    thread = read_thread(service, args.thread_id)
    skipped = thread.total_messages - len(thread.messages)
    if skipped:
        print(f"Showing the newest {len(thread.messages)} of {thread.total_messages} messages.\n")
    for number, email in enumerate(thread.messages, start=skipped + 1):
        print(f"--- Message {number} of {thread.total_messages} ---")
        _print_email(email)
        print()


def _service_for(tool: str, tool_args: Mapping[str, Any]) -> Any:
    """Get the Gmail service. If that fails, the tool never runs, so log it here."""
    try:
        return get_service()
    except GmailAgentError:
        log_action(tool, tool_args, "error")
        raise


def _print_email(email: Email) -> None:
    print(f"ID: {email.id}")
    print(f"Thread: {email.thread_id}")
    print(f"From: {email.sender}")
    print(f"To: {email.to}")
    print(f"Cc: {email.cc}")
    print(f"Date: {email.date}")
    print(f"Subject: {email.subject}")
    print(f"Labels: {', '.join(email.labels)}")
    for item in email.attachments:
        print(f"Attachment: {item.filename} ({item.mime_type}, {item.size} bytes)")
    print()
    print(email.body)


if __name__ == "__main__":
    sys.exit(main())
