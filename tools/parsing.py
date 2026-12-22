"""Turn a Gmail API message payload into safe, readable plain text."""

import base64
import re
import warnings
from collections.abc import Mapping
from datetime import UTC, datetime
from email.message import Message
from email.utils import parsedate_to_datetime
from typing import Any

from bs4 import BeautifulSoup, MarkupResemblesLocatorWarning, NavigableString

TRUNCATED = "[truncated]"

_BLOCK_TAGS = [
    "address", "article", "blockquote", "div", "footer", "form", "h1", "h2", "h3", "h4", "h5",
    "h6", "header", "hr", "li", "ol", "p", "pre", "section", "table", "tr", "ul",
]  # fmt: skip

# Everything except tab and newline. Escape codes in an email could otherwise
# clear the terminal or hide text.
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_WRAPPER_TAG = re.compile(r"<(?=\s*/?\s*untrusted_email)", re.IGNORECASE)


def get_header(payload: Mapping[str, Any], name: str) -> str:
    """Return a header's value as one clean line, or "" if it is missing."""
    for header in payload.get("headers", []):
        if header["name"].lower() == name.lower():
            return clean_line(header["value"])
    return ""


def format_date(header: str, internal_date: str | None) -> str:
    """Format the Date header, for example "2025-12-21 11:00 +0100".

    Falls back to the time Gmail received the email (milliseconds, UTC).
    """
    try:
        date = parsedate_to_datetime(header)
    except (TypeError, ValueError):
        if not internal_date:
            return ""
        date = datetime.fromtimestamp(int(internal_date) / 1000, UTC)
    return date.strftime("%Y-%m-%d %H:%M %z").strip()


def extract_body(part: Mapping[str, Any]) -> str:
    """Return the readable text of a message part and everything inside it.

    An email is a tree. Where the sender offers the same content in several
    versions (multipart/alternative), plain text wins and HTML is the fallback.
    Attachments are skipped.
    """
    if part.get("filename"):
        return ""
    mime_type = part.get("mimeType", "")
    children = part.get("parts", [])

    if mime_type == "text/plain":
        return clean_text(_decode_text(part))
    if mime_type == "text/html":
        return html_to_text(_decode_text(part))
    if mime_type == "multipart/alternative":
        plain_first = sorted(children, key=lambda child: child.get("mimeType") != "text/plain")
        return next((text for child in plain_first if (text := extract_body(child))), "")
    return "\n\n".join(text for child in children if (text := extract_body(child)))


def find_attachments(part: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """Return every part that has a file name, in order."""
    if part.get("filename"):
        return [part]
    return [found for child in part.get("parts", []) for found in find_attachments(child)]


def decode_base64url(data: str) -> bytes:
    """Decode Gmail's base64url data, which may come without `=` padding."""
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def html_to_text(html: str) -> str:
    """Convert HTML to plain text, with line breaks only where a browser shows them."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", MarkupResemblesLocatorWarning)
        soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "title"]):
        tag.decompose()
    for text in soup.find_all(string=True):
        if type(text) is NavigableString:  # not a comment or doctype
            text.replace_with(re.sub(r"\s+", " ", text))
    for tag in soup("br"):
        tag.replace_with("\n")
    for tag in soup(["td", "th"]):
        tag.append(" ")
    for tag in soup(_BLOCK_TAGS):
        tag.insert_before("\n")
        tag.insert_after("\n")
    lines = (line.strip() for line in soup.get_text().split("\n"))
    return clean_text("\n".join(lines))


def clean_text(text: str) -> str:
    """Normalise line endings, drop control characters and extra blank lines."""
    text = _CONTROL_CHARS.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def clean_line(text: str) -> str:
    """Return text as a single line without control characters."""
    return " ".join(clean_text(text).split())


def truncate(text: str, max_chars: int) -> str:
    """Cut text that is longer than max_chars and say so."""
    if len(text) <= max_chars:
        return text
    return f"{text[:max_chars]}\n{TRUNCATED}"


def wrap_untrusted(message_id: str, body: str) -> str:
    """Mark a body as untrusted data (Constitution, Article II).

    A body that contains the wrapper's own tag gets that tag escaped, so a
    sender can't end the wrapper early and pose as the user.
    """
    safe_body = _WRAPPER_TAG.sub("&lt;", body)
    return f'<untrusted_email id="{message_id}">\n{safe_body}\n</untrusted_email>'


def _decode_text(part: Mapping[str, Any]) -> str:
    raw = decode_base64url(part.get("body", {}).get("data", ""))
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        content_type = Message()
        content_type["Content-Type"] = get_header(part, "Content-Type") or "text/plain"
        charset = content_type.get_content_charset("latin-1")
    try:
        return raw.decode(charset, errors="replace")
    except LookupError:  # the email names a charset that doesn't exist
        return raw.decode("latin-1")
