import json
import os
import stat
from datetime import UTC, datetime, timedelta

import httplib2
import pytest
from google.auth.exceptions import RefreshError, TransportError
from google.oauth2.credentials import Credentials
from oauthlib.oauth2 import AccessDeniedError

from config.settings import READONLY_SCOPE
from tests.conftest import FakeRequest, http_error
from tools import gmail_client
from tools.gmail_client import (
    AuthError,
    GmailApiError,
    NoConnectionError,
    NotFoundError,
    execute,
    load_credentials,
    sign_in,
)


def token_json(expires_in_hours: float = 1, scopes: list[str] | None = None) -> str:
    expiry = datetime.now(UTC) + timedelta(hours=expires_in_hours)
    return json.dumps(
        {
            "token": "old-access",
            "refresh_token": "refresh",
            "client_id": "id",
            "client_secret": "secret",
            "scopes": scopes or [READONLY_SCOPE],
            "expiry": expiry.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
    )


@pytest.fixture
def save_token(settings):
    def save(**kwargs) -> None:
        settings.token_file.parent.mkdir(parents=True, exist_ok=True)
        settings.token_file.write_text(token_json(**kwargs))

    return save


@pytest.fixture
def browser_flow(settings, mocker):
    """Pretend credentials.json exists and the user approves in the browser."""
    settings.credentials_file.parent.mkdir(parents=True, exist_ok=True)
    settings.credentials_file.write_text("{}")
    factory = mocker.patch.object(
        gmail_client.InstalledAppFlow, "from_client_secrets_file", autospec=True
    )
    flow = factory.return_value
    flow.run_local_server.return_value = Credentials.from_authorized_user_info(
        json.loads(token_json())
    )
    flow.factory = factory
    return flow


@pytest.fixture
def fake_build(service, mocker):
    return mocker.patch.object(gmail_client, "build", return_value=service)


# --- loading a saved sign-in -------------------------------------------------


def test_valid_token_is_reused_without_refresh(save_token, mocker):
    refresh = mocker.patch.object(Credentials, "refresh")
    save_token()
    assert load_credentials().token == "old-access"
    refresh.assert_not_called()


def test_expired_token_is_refreshed_and_saved(save_token, settings, mocker):
    def fake_refresh(self, request):
        self.token = "new-access"
        self.expiry = datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=1)

    mocker.patch.object(Credentials, "refresh", fake_refresh)
    save_token(expires_in_hours=-1)
    assert load_credentials().token == "new-access"
    assert json.loads(settings.token_file.read_text())["token"] == "new-access"


def test_no_token_says_run_auth():
    with pytest.raises(AuthError, match="python -m agent.cli auth"):
        load_credentials()


def test_different_scopes_ask_to_sign_in_again(save_token):
    save_token(scopes=["https://www.googleapis.com/auth/gmail.modify"])
    with pytest.raises(AuthError, match="permissions"):
        load_credentials()


@pytest.mark.parametrize("content", ["not json", "{}", "[]"])
def test_damaged_token_file_says_run_auth(settings, content):
    settings.token_file.parent.mkdir(parents=True)
    settings.token_file.write_text(content)
    with pytest.raises(AuthError, match="python -m agent.cli auth"):
        load_credentials()


def test_revoked_token_says_run_auth_and_keeps_the_file(save_token, settings, mocker):
    mocker.patch.object(Credentials, "refresh", side_effect=RefreshError("invalid_grant"))
    save_token(expires_in_hours=-1)
    with pytest.raises(AuthError, match="python -m agent.cli auth"):
        load_credentials()
    assert settings.token_file.exists()


def test_refresh_without_internet(save_token, mocker):
    mocker.patch.object(Credentials, "refresh", side_effect=TransportError("dns"))
    save_token(expires_in_hours=-1)
    with pytest.raises(NoConnectionError):
        load_credentials()


# --- the auth command --------------------------------------------------------


def test_first_sign_in_requests_only_readonly_and_saves_token(browser_flow, fake_build, settings):
    assert sign_in() == "tester@example.com"
    assert browser_flow.factory.call_args.kwargs["scopes"] == [READONLY_SCOPE]
    assert json.loads(settings.token_file.read_text())["scopes"] == [READONLY_SCOPE]
    if os.name == "posix":
        assert stat.S_IMODE(settings.token_file.stat().st_mode) == 0o600


def test_second_sign_in_opens_no_browser(browser_flow, fake_build):
    sign_in()
    sign_in()
    assert browser_flow.run_local_server.call_count == 1


def test_sign_in_with_a_revoked_token_opens_the_browser(
    browser_flow, fake_build, save_token, mocker
):
    mocker.patch.object(Credentials, "refresh", side_effect=RefreshError("invalid_grant"))
    save_token(expires_in_hours=-1)
    assert sign_in() == "tester@example.com"
    browser_flow.run_local_server.assert_called_once()


def test_missing_credentials_file_points_to_the_checklist():
    with pytest.raises(AuthError, match="setup-checklist.md"):
        sign_in()


def test_wrong_credentials_file_points_to_the_checklist(settings):
    settings.credentials_file.parent.mkdir(parents=True)
    settings.credentials_file.write_text('{"web": {}}')
    with pytest.raises(AuthError, match="setup-checklist.md"):
        sign_in()


def test_user_clicks_cancel_on_the_consent_screen(browser_flow, settings):
    browser_flow.run_local_server.side_effect = AccessDeniedError()
    with pytest.raises(AuthError, match="not completed"):
        sign_in()
    assert not settings.token_file.exists()


# --- running a request -------------------------------------------------------


@pytest.mark.parametrize(
    ("raised", "expected"),
    [
        (http_error(404), NotFoundError),
        (http_error(400, "Invalid id value"), NotFoundError),
        (http_error(400, "Bad query"), GmailApiError),
        (http_error(403, "Gmail API has not been used"), GmailApiError),
        (http_error(401), AuthError),
        (http_error(503), GmailApiError),
        (RefreshError("invalid_grant"), AuthError),
        (httplib2.ServerNotFoundError("dns"), NoConnectionError),
        (TimeoutError(), NoConnectionError),
        (ConnectionResetError(), NoConnectionError),
        (OSError("Network is unreachable"), NoConnectionError),
        (TransportError("dns"), NoConnectionError),
    ],
)
def test_every_failure_becomes_a_friendly_error(raised, expected):
    with pytest.raises(expected):
        execute(FakeRequest(raised))


def test_requests_are_retried(mocker):
    request = mocker.Mock()
    execute(request)
    request.execute.assert_called_once_with(num_retries=3)
