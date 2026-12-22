"""Shared test helpers. No test here talks to the real Gmail."""

import json
from pathlib import Path
from typing import Any

import httplib2
import pytest
from googleapiclient.errors import HttpError

import config.settings as settings_module
from config.settings import Settings, load_settings

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def http_error(status: int, message: str = "Some Gmail error") -> HttpError:
    """Build the same exception the Google client raises for a failed request."""
    content = json.dumps({"error": {"code": status, "message": message}}).encode()
    response = httplib2.Response({"status": status, "content-type": "application/json"})
    return HttpError(response, content, uri="https://gmail.googleapis.com/")


class FakeRequest:
    def __init__(self, result: Any) -> None:
        self._result = result

    def execute(self, num_retries: int = 0) -> Any:
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


class FakeGmailService:
    """Imitates `service.users().messages().get(...).execute()` with fixtures.

    `calls` records every request, so tests can check what was asked of Gmail.
    Put an exception in `messages_by_id`, `threads_by_id`, `list_result` or
    `profile` to simulate a failure.
    """

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.messages_by_id: dict[str, Any] = {}
        self.threads_by_id: dict[str, Any] = {}
        self.list_result: Any = None
        self.profile: Any = {"emailAddress": "tester@example.com"}
        for name in ("plain", "html_only", "alternative", "nested_attachment", "long_body"):
            message = load_fixture(name)
            self.messages_by_id[message["id"]] = message
        for name in ("thread_3", "thread_30"):
            thread = load_fixture(name)
            self.threads_by_id[thread["id"]] = thread

    def users(self) -> "FakeGmailService":
        return self

    def messages(self) -> "_FakeMessages":
        return _FakeMessages(self)

    def threads(self) -> "_FakeThreads":
        return _FakeThreads(self)

    def getProfile(self, **kwargs: Any) -> FakeRequest:  # noqa: N802 (Google's name)
        self.calls.append(("getProfile", kwargs))
        return FakeRequest(self.profile)


class _FakeMessages:
    def __init__(self, service: FakeGmailService) -> None:
        self._service = service

    def list(self, **kwargs: Any) -> FakeRequest:
        self._service.calls.append(("messages.list", kwargs))
        result = self._service.list_result
        if result is None:
            ids = list(self._service.messages_by_id)[: kwargs["maxResults"]]
            result = {"messages": [{"id": i} for i in ids]}
        return FakeRequest(result)

    def get(self, **kwargs: Any) -> FakeRequest:
        self._service.calls.append(("messages.get", kwargs))
        missing = http_error(404, "Requested entity was not found.")
        return FakeRequest(self._service.messages_by_id.get(kwargs["id"], missing))


class _FakeThreads:
    def __init__(self, service: FakeGmailService) -> None:
        self._service = service

    def get(self, **kwargs: Any) -> FakeRequest:
        self._service.calls.append(("threads.get", kwargs))
        missing = http_error(404, "Requested entity was not found.")
        return FakeRequest(self._service.threads_by_id.get(kwargs["id"], missing))


@pytest.fixture
def service() -> FakeGmailService:
    return FakeGmailService()


@pytest.fixture(autouse=True)
def settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    """Give every test its own files, so tests never touch real secrets or logs."""
    test_settings = load_settings(
        {
            "GOOGLE_CREDENTIALS_FILE": str(tmp_path / "secrets" / "credentials.json"),
            "GOOGLE_TOKEN_FILE": str(tmp_path / "secrets" / "token.json"),
            "ACTIONS_LOG": str(tmp_path / "actions.log"),
        }
    )
    monkeypatch.setattr(settings_module, "_cached", test_settings)
    return test_settings


@pytest.fixture
def log_lines(settings: Settings):
    """Return a function that reads actions.log as a list of dicts."""

    def read() -> list[dict[str, Any]]:
        if not settings.actions_log.exists():
            return []
        text = settings.actions_log.read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines()]

    return read
