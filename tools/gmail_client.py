"""Signing in to Gmail and running requests. The only module that knows OAuth.

Everything that can go wrong with Google or the network leaves this module as
a `GmailAgentError` whose text can be shown to the user as it is.
"""

import json
import os
import webbrowser
from typing import Any

import httplib2
from google.auth.exceptions import GoogleAuthError, RefreshError, TransportError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from oauthlib.oauth2 import OAuth2Error

from config.settings import get_settings

RUN_AUTH = "Run: uv run python -m agent.cli auth"
CHECKLIST = "specs/001-oauth-readonly/setup-checklist.md"
RETRIES = 3

# OSError covers timeouts, DNS failures, refused connections and `requests` errors.
_NETWORK_ERRORS = (TransportError, httplib2.HttpLib2Error, OSError)


class GmailAgentError(Exception):
    """Base class. The message is written for the user."""


class AuthError(GmailAgentError):
    """The user has to sign in (again) or fix credentials.json."""


class NotFoundError(GmailAgentError):
    def __init__(self) -> None:
        super().__init__("Email not found.")


class GmailApiError(GmailAgentError):
    """Gmail refused the request, for example because of an invalid query."""


class NoConnectionError(GmailAgentError):
    def __init__(self) -> None:
        super().__init__("No connection to Gmail. Check your internet and try again.")


def execute(request: Any) -> Any:
    """Run a Gmail request, retrying rate limits and temporary server errors."""
    try:
        return request.execute(num_retries=RETRIES)
    except HttpError as error:
        raise _friendly_http_error(error) from error
    except RefreshError as error:
        raise _sign_in_expired() from error
    except _NETWORK_ERRORS as error:
        raise NoConnectionError() from error


def get_service() -> Any:
    """Return a Gmail service for the saved sign-in. Never opens a browser."""
    return _build_service(load_credentials())


def sign_in() -> str:
    """Sign in and return the account's email address.

    A saved sign-in that still works is reused. Otherwise the browser opens on
    Google's consent screen.
    """
    try:
        return _email_address(load_credentials())
    except AuthError:
        credentials = _sign_in_with_browser()
    _save_token(credentials)
    return _email_address(credentials)


def load_credentials() -> Credentials:
    """Load the saved sign-in and refresh it if it has expired."""
    settings = get_settings()
    if not settings.token_file.exists():
        raise AuthError(f"You are not signed in. {RUN_AUTH}")
    try:
        info = json.loads(settings.token_file.read_text(encoding="utf-8"))
        # No scopes argument, so credentials.scopes shows what the token really has.
        credentials = Credentials.from_authorized_user_info(info)
    except (ValueError, AttributeError) as error:
        raise AuthError(f"The saved sign-in is damaged. {RUN_AUTH}") from error

    if set(credentials.scopes or ()) != set(settings.scopes):
        raise AuthError(f"The app's Gmail permissions have changed. {RUN_AUTH}")

    if not credentials.valid:
        try:
            credentials.refresh(Request())
        except RefreshError as error:
            raise _sign_in_expired() from error
        except _NETWORK_ERRORS as error:
            raise NoConnectionError() from error
        _save_token(credentials)
    return credentials


def _sign_in_with_browser() -> Credentials:
    settings = get_settings()
    if not settings.credentials_file.exists():
        raise AuthError(f"{settings.credentials_file} is missing. See step E in {CHECKLIST}")
    try:
        flow = InstalledAppFlow.from_client_secrets_file(
            str(settings.credentials_file), scopes=list(settings.scopes)
        )
    except ValueError as error:
        raise AuthError(
            f"{settings.credentials_file} is not a Desktop app client file. "
            f"See step E in {CHECKLIST}"
        ) from error
    try:
        # "select_account" always shows the account list, so you can't approve your main
        # account by accident. "consent" makes Google send a refresh token every time.
        return flow.run_local_server(port=0, prompt="select_account consent")
    except webbrowser.Error as error:
        raise AuthError("No web browser could be opened for the sign-in.") from error
    except (OAuth2Error, GoogleAuthError, Warning) as error:
        # oauthlib raises a Warning when the user approved other permissions than requested.
        raise AuthError(f"The sign-in was not completed. {RUN_AUTH}") from error
    except _NETWORK_ERRORS as error:
        raise NoConnectionError() from error


def _save_token(credentials: Credentials) -> None:
    """Save the token so that only the current user can read it (macOS/Linux)."""
    path = get_settings().token_file
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        path.chmod(0o600)  # the mode above is ignored when the file already exists
        file.write(credentials.to_json())


def _build_service(credentials: Credentials) -> Any:
    return build("gmail", "v1", credentials=credentials, cache_discovery=False)


def _email_address(credentials: Credentials) -> str:
    service = _build_service(credentials)
    return execute(service.users().getProfile(userId="me"))["emailAddress"]


def _sign_in_expired() -> AuthError:
    return AuthError(f"Your sign-in has expired or was revoked. {RUN_AUTH}")


def _friendly_http_error(error: HttpError) -> GmailAgentError:
    status = error.resp.status
    message = error.reason or "unknown error"
    # Gmail answers 400 "Invalid id value" when the text can't be an ID at all.
    if status == 404 or (status == 400 and "invalid id" in message.lower()):
        return NotFoundError()
    if status == 401:
        return _sign_in_expired()
    return GmailApiError(f"Gmail refused the request: {message}")
