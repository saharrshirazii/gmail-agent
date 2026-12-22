import pytest

from tests.conftest import http_error
from tools.gmail_client import NotFoundError
from tools.gmail_read import AttachmentInfo, read_email


def inner(body: str) -> str:
    """Remove the first and last line (the untrusted wrapper)."""
    return "\n".join(body.split("\n")[1:-1])


def test_plain_email_has_every_field(service):
    email = read_email(service, "plain1")
    assert email.id == "plain1"
    assert email.thread_id == "t_plain1"
    assert email.sender == "Alice Example <alice@example.com>"
    assert email.to == "Test User <tester@example.com>"
    assert email.cc == "Bob Example <bob@example.com>"
    assert email.date == "2025-12-21 11:00 +0100"
    assert email.subject == "Lunch on Friday"
    assert email.labels == ["INBOX", "UNREAD"]
    assert email.attachments == []
    assert email.body == (
        '<untrusted_email id="plain1">\n'
        "Hello Tester,\n\nLunch on Friday? ☕\n\nAlice\n"
        "</untrusted_email>"
    )


def test_html_only_email_is_readable_text(service):
    body = inner(read_email(service, "html1").body)
    assert body == "Big sale\n\nHello Tester, save 20%.\n\nFirst\nSecond"


def test_plain_version_is_preferred(service):
    assert inner(read_email(service, "alt1").body) == "The plain version."


def test_attachments_are_listed_but_not_opened(service):
    email = read_email(service, "att1")
    assert inner(email.body) == "Invoice attached."
    assert email.attachments == [
        AttachmentInfo("logo.png", "image/png", 512),
        AttachmentInfo("invoice.pdf", "application/pdf", 20480),
        AttachmentInfo("notes.txt", "text/plain", 22),
    ]


def test_long_body_is_cut(service):
    assert inner(read_email(service, "long1").body) == "x" * 20_000 + "\n[truncated]"


def test_unknown_id(service):
    with pytest.raises(NotFoundError, match="Email not found."):
        read_email(service, "nope")


def test_malformed_id(service):
    """Gmail answers 400, not 404, when the text can't be an ID at all."""
    service.messages_by_id["???"] = http_error(400, "Invalid id value")
    with pytest.raises(NotFoundError):
        read_email(service, "???")


def test_empty_id_never_reaches_gmail(service):
    with pytest.raises(NotFoundError):
        read_email(service, " ")
    assert service.calls == []
