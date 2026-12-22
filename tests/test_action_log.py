import re

import pytest

from tools.action_log import logged_action


def test_success_writes_one_line(log_lines):
    with logged_action("read_email", {"message_id": "abc"}):
        pass
    (line,) = log_lines()
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", line.pop("ts"))
    assert line == {"tool": "read_email", "args": {"message_id": "abc"}, "outcome": "ok"}


def test_error_is_logged_without_its_text_and_still_raised(log_lines):
    with pytest.raises(ValueError):
        with logged_action("read_email", {"message_id": "abc"}):
            raise ValueError("text that could contain private data")
    (line,) = log_lines()
    assert line["outcome"] == "error"
    assert "private" not in str(line)


def test_ctrl_c_is_logged_as_cancelled(log_lines):
    with pytest.raises(KeyboardInterrupt):
        with logged_action("auth", {}):
            raise KeyboardInterrupt
    assert log_lines()[0]["outcome"] == "cancelled"


def test_lines_are_appended_and_newlines_cannot_forge_a_line(log_lines):
    with logged_action("search_emails", {"query": 'x\n{"tool":"fake"}'}):
        pass
    with logged_action("search_emails", {"query": "سلام"}):
        pass
    assert len(log_lines()) == 2
    assert log_lines()[1]["args"]["query"] == "سلام"
