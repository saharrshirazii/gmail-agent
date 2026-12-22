"""Read-only Gmail tools: search_emails, read_email and read_thread.

These are plain functions without any AI. Each takes a signed-in Gmail `service`
(or a fake one in tests), returns dataclasses and writes one line to actions.log.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from html import unescape
from typing import Any

from config.settings import get_settings
from tools.action_log import logged_action
from tools.gmail_client import NotFoundError, execute
from tools.parsing import (
    clean_line,
    extract_body,
    find_attachments,
    format_date,
    get_header,
    truncate,
    wrap_untrusted,
)


@dataclass(frozen=True)
class EmailSummary:
    """One search result."""

    id: str
    thread_id: str
    date: str
    sender: str
    subject: str
    snippet: str


@dataclass(frozen=True)
class AttachmentInfo:
    """An attachment's description, without its content."""

    filename: str
    mime_type: str
    size: int  # bytes


@dataclass(frozen=True)
class Email(EmailSummary):
    """A full email. `body` is plain text inside an <untrusted_email> wrapper."""

    to: str
    cc: str
    labels: list[str]
    body: str
    attachments: list[AttachmentInfo]


@dataclass(frozen=True)
class Thread:
    """A conversation, oldest email first.

    `messages` holds only the newest ones when the thread is longer than the
    configured cap; `total_messages` is the real count.
    """

    id: str
    messages: list[Email]
    total_messages: int


def search_emails(service: Any, query: str, max_results: int | None = None) -> list[EmailSummary]:
    """Search Gmail with Gmail query syntax (e.g. 'from:alice is:unread').

    Returns id, thread_id, date, sender, subject and snippet for each match,
    10 matches by default and never more than 50.
    """
    settings = get_settings()
    limit = settings.search_default_limit if max_results is None else max_results
    if limit < 1:
        raise ValueError("max_results must be at least 1")
    limit = min(limit, settings.search_max_limit)

    with logged_action("search_emails", {"query": query, "max_results": limit}):
        messages = service.users().messages()
        found = execute(messages.list(userId="me", q=query, maxResults=limit))
        results = []
        for item in found.get("messages", []):
            request = messages.get(
                userId="me",
                id=item["id"],
                format="metadata",
                metadataHeaders=["From", "Subject", "Date"],
            )
            try:
                results.append(EmailSummary(**_summary_fields(execute(request))))
            except NotFoundError:
                continue  # deleted between the search and this request
        return results


def read_email(service: Any, message_id: str) -> Email:
    """Read one email by message ID. Body is plain text, wrapped as untrusted data."""
    with logged_action("read_email", {"message_id": message_id}):
        _require_id(message_id)
        request = service.users().messages().get(userId="me", id=message_id, format="full")
        return _to_email(execute(request))


def read_thread(service: Any, thread_id: str) -> Thread:
    """Read a thread, oldest message first. Only the newest 25 messages are returned."""
    with logged_action("read_thread", {"thread_id": thread_id}):
        _require_id(thread_id)
        request = service.users().threads().get(userId="me", id=thread_id, format="full")
        raw = execute(request)
        messages = sorted(raw.get("messages", []), key=lambda m: int(m.get("internalDate", 0)))
        shown = messages[-get_settings().thread_max_messages :]
        return Thread(
            id=raw["id"],
            messages=[_to_email(message) for message in shown],
            total_messages=len(messages),
        )


def _require_id(value: str) -> None:
    """An empty ID would turn "get one email" into "list all emails"."""
    if not value.strip():
        raise NotFoundError()


def _summary_fields(message: Mapping[str, Any]) -> dict[str, str]:
    payload = message.get("payload", {})
    return {
        "id": message["id"],
        "thread_id": message["threadId"],
        "date": format_date(get_header(payload, "Date"), message.get("internalDate")),
        "sender": get_header(payload, "From"),
        "subject": get_header(payload, "Subject"),
        "snippet": clean_line(unescape(message.get("snippet", ""))),
    }


def _to_email(message: Mapping[str, Any]) -> Email:
    payload = message.get("payload", {})
    body = truncate(extract_body(payload), get_settings().body_max_chars)
    return Email(
        **_summary_fields(message),
        to=get_header(payload, "To"),
        cc=get_header(payload, "Cc"),
        labels=list(message.get("labelIds", [])),
        body=wrap_untrusted(message["id"], body),
        attachments=[
            AttachmentInfo(
                filename=clean_line(part["filename"]),
                mime_type=part.get("mimeType", ""),
                size=part.get("body", {}).get("size", 0),
            )
            for part in find_attachments(payload)
        ],
    )
