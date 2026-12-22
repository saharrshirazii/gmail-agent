import pytest

from agent import cli
from tests.conftest import http_error
from tools.gmail_client import AuthError


@pytest.fixture
def signed_in(service, mocker):
    mocker.patch.object(cli, "get_service", return_value=service)
    return service


def test_auth(mocker, capsys, log_lines):
    mocker.patch.object(cli, "sign_in", return_value="tester@example.com")
    assert cli.main(["auth"]) == 0
    assert capsys.readouterr().out == "Signed in as tester@example.com\n"
    assert [(x["tool"], x["outcome"]) for x in log_lines()] == [("auth", "ok")]


def test_search_prints_one_line_per_result(signed_in, capsys):
    signed_in.messages_by_id["plain1"]["snippet"] = "two\nlines"
    assert cli.main(["search", "newer_than:7d", "--max", "2"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 2
    assert lines[0] == (
        "plain1 | t_plain1 | 2025-12-21 11:00 +0100 | Alice Example <alice@example.com>"
        " | Lunch on Friday | two lines"
    )


def test_search_without_results(signed_in, capsys):
    signed_in.list_result = {}
    assert cli.main(["search", "nothing"]) == 0
    assert capsys.readouterr().out == "No emails found.\n"


def test_search_limit_must_be_positive(signed_in, capsys):
    with pytest.raises(SystemExit):
        cli.main(["search", "x", "--max", "0"])
    assert "at least 1" in capsys.readouterr().err


def test_read(signed_in, capsys):
    assert cli.main(["read", "att1"]) == 0
    out = capsys.readouterr().out
    assert "Subject: Invoice 42\n" in out
    assert "Labels: INBOX, UNREAD\n" in out
    assert "Attachment: invoice.pdf (application/pdf, 20480 bytes)\n" in out
    assert '<untrusted_email id="att1">\nInvoice attached.\n</untrusted_email>' in out


def test_thread_note(signed_in, capsys):
    assert cli.main(["thread", "thread30"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Showing the newest 25 of 30 messages.\n")
    assert "--- Message 5 of 30 ---" not in out
    assert "--- Message 6 of 30 ---\nID: thread30_m06\n" in out
    assert "--- Message 30 of 30 ---\nID: thread30_m30\n" in out
    cli.main(["thread", "thread3"])
    assert "Showing the newest" not in capsys.readouterr().out


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        (http_error(404), "Email not found."),
        (http_error(403, "Gmail API is disabled"), "Gmail API is disabled"),
        (TimeoutError(), "No connection to Gmail. Check your internet and try again."),
    ],
)
def test_errors_are_one_friendly_line(signed_in, capsys, failure, message):
    signed_in.messages_by_id["x"] = failure
    assert cli.main(["read", "x"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.count("\n") == 1
    assert message in captured.err


def test_sign_in_problem_before_a_tool_runs_is_still_logged(mocker, capsys, log_lines):
    mocker.patch.object(cli, "get_service", side_effect=AuthError("Run: auth"))
    assert cli.main(["read", "abc"]) == 1
    assert capsys.readouterr().err == "Run: auth\n"
    (line,) = log_lines()
    assert (line["tool"], line["args"], line["outcome"]) == (
        "read_email",
        {"message_id": "abc"},
        "error",
    )


def test_a_failed_tool_is_logged_once(signed_in, log_lines):
    cli.main(["read", "nope"])
    assert len(log_lines()) == 1
