"""Step 1 must not be able to change the mailbox (FR-013)."""

import ast

import pytest

from config.settings import PROJECT_ROOT, READONLY_SCOPE, ConfigError, load_settings

FORBIDDEN_CALLS = {
    "modify", "trash", "untrash", "delete", "send", "insert", "import_",
    "create", "update", "patch", "batchModify", "batchDelete",
}  # fmt: skip


def test_only_the_readonly_scope_is_configured():
    assert READONLY_SCOPE == "https://www.googleapis.com/auth/gmail.readonly"
    assert load_settings({}).scopes == (READONLY_SCOPE,)


@pytest.mark.parametrize(
    "scopes",
    [
        "https://www.googleapis.com/auth/gmail.modify",
        f"{READONLY_SCOPE} https://mail.google.com/",
    ],
)
def test_a_wider_scope_in_env_is_refused(scopes):
    with pytest.raises(ConfigError, match="GMAIL_SCOPES"):
        load_settings({"GMAIL_SCOPES": scopes})


def test_no_code_calls_a_gmail_write_method():
    files = [*PROJECT_ROOT.glob("tools/**/*.py"), *PROJECT_ROOT.glob("agent/**/*.py")]
    assert files
    for path in files:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Attribute):
                assert node.attr not in FORBIDDEN_CALLS, f"{path}:{node.lineno} .{node.attr}"
