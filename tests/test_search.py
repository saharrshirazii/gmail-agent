import pytest

from tests.conftest import http_error
from tools.gmail_client import GmailApiError
from tools.gmail_read import EmailSummary, search_emails


def list_call(service):
    return next(kwargs for name, kwargs in service.calls if name == "messages.list")


def test_result_has_every_field(service):
    service.list_result = {"messages": [{"id": "plain1"}]}
    assert search_emails(service, "from:alice") == [
        EmailSummary(
            id="plain1",
            thread_id="t_plain1",
            date="2025-12-21 11:00 +0100",
            sender="Alice Example <alice@example.com>",
            subject="Lunch on Friday",
            snippet="Hello Tester, Lunch on Friday? It's on me",
        )
    ]
    assert list_call(service)["q"] == "from:alice"


def test_only_metadata_is_requested(service):
    search_emails(service, "x")
    formats = {kwargs["format"] for name, kwargs in service.calls if name == "messages.get"}
    assert formats == {"metadata"}


def test_default_is_10_and_max_is_50(service):
    search_emails(service, "x")
    assert list_call(service)["maxResults"] == 10
    service.calls.clear()
    search_emails(service, "x", max_results=500)
    assert list_call(service)["maxResults"] == 50


def test_limit_below_one_is_refused(service):
    with pytest.raises(ValueError, match="at least 1"):
        search_emails(service, "x", max_results=0)


def test_no_match_returns_empty_list(service):
    service.list_result = {"resultSizeEstimate": 0}
    assert search_emails(service, "nothing") == []


def test_invalid_query_shows_gmails_message(service):
    service.list_result = http_error(400, "Invalid query")
    with pytest.raises(GmailApiError, match="Invalid query"):
        search_emails(service, "bad")


def test_email_deleted_during_the_search_is_skipped(service):
    service.list_result = {"messages": [{"id": "gone"}, {"id": "plain1"}]}
    assert [e.id for e in search_emails(service, "x")] == ["plain1"]
