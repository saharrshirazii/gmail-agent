import pytest

from tools.gmail_client import NotFoundError
from tools.gmail_read import read_email, read_thread, search_emails


@pytest.mark.parametrize(
    ("call", "tool", "args"),
    [
        (
            lambda s: search_emails(s, "from:alice"),
            "search_emails",
            {"query": "from:alice", "max_results": 10},
        ),
        (lambda s: read_email(s, "plain1"), "read_email", {"message_id": "plain1"}),
        (lambda s: read_thread(s, "thread3"), "read_thread", {"thread_id": "thread3"}),
    ],
)
def test_each_tool_writes_one_line_without_email_text(
    service, log_lines, settings, call, tool, args
):
    call(service)
    (line,) = log_lines()
    assert (line["tool"], line["args"], line["outcome"]) == (tool, args, "ok")
    raw = settings.actions_log.read_text()
    assert "Lunch" not in raw
    assert "Message number" not in raw


def test_a_failed_call_is_logged_as_error(service, log_lines):
    with pytest.raises(NotFoundError):
        read_email(service, "nope")
    (line,) = log_lines()
    assert line["outcome"] == "error"
