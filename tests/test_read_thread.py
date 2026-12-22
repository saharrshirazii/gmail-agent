import pytest

from tools.gmail_client import NotFoundError
from tools.gmail_read import read_thread


def test_messages_are_oldest_first(service):
    thread = read_thread(service, "thread3")
    assert thread.id == "thread3"
    assert [m.id for m in thread.messages] == ["thread3_m01", "thread3_m02", "thread3_m03"]
    assert thread.total_messages == 3
    assert "Message number 1" in thread.messages[0].body
    assert thread.messages[0].body.startswith('<untrusted_email id="thread3_m01">')


def test_only_the_newest_25_are_returned_oldest_first(service):
    thread = read_thread(service, "thread30")
    assert len(thread.messages) == 25
    assert thread.messages[0].id == "thread30_m06"
    assert thread.messages[-1].id == "thread30_m30"
    assert thread.total_messages == 30


def test_unknown_thread(service):
    with pytest.raises(NotFoundError, match="Email not found."):
        read_thread(service, "nope")
