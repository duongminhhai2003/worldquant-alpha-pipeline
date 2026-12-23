import base64
import getpass
import json
import time
from collections.abc import Callable
from http.cookiejar import CookieJar
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener

from .ports import Authenticator


class BrainApiError(RuntimeError):
    """A BRAIN request failed or returned an unexpected response."""


class BrainAuthenticationError(BrainApiError):
    """Interactive BRAIN authentication could not be completed."""


class BrainAuthenticator(Authenticator):
    """In-memory BRAIN session with an explicit, user-completed persona challenge."""

    def __init__(
        self,
        base_url: str = "https://api.worldquantbrain.com",
        *,
        timeout: float = 30,
        biometric_timeout: float = 300,
        poll_interval: float = 3,
        credentials_provider: Callable[[], tuple[str, str]] | None = None,
        input_fn: Callable[[str], str] = input,
        opener: Any | None = None,
    ) -> None:
        parsed = urlsplit(base_url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("BRAIN base_url must be an absolute HTTPS URL")
        if timeout <= 0 or biometric_timeout <= 0 or poll_interval <= 0:
            raise ValueError("timeouts and poll_interval must be positive")
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._biometric_timeout = biometric_timeout
        self._poll_interval = poll_interval
        self._credentials_provider = credentials_provider or self._prompt_credentials
        self._input = input_fn
        self._cookies = CookieJar()
        self._opener = opener or build_opener(HTTPCookieProcessor(self._cookies))

    def is_session_valid(self) -> bool:
        status, _, body = self._request("GET", f"{self._base_url}/authentication")
        if status in (401, 403):
            return False
        self._raise_for_status(status, body)
        try:
            payload = json.loads(body)
            expiry = float(payload["token"]["expiry"])
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise BrainApiError("BRAIN returned an invalid authentication status response") from exc
        return expiry > 0

    def reauthenticate_interactively(self) -> bool:
        self._cookies.clear()
        email, password = self._credentials_provider()
        if not email.strip() or not password:
            raise BrainAuthenticationError("BRAIN email and password are required")
        credential = base64.b64encode(f"{email}:{password}".encode("utf-8")).decode("ascii")
        auth_url = f"{self._base_url}/authentication"
        status, headers, body = self._request(
            "POST", auth_url, headers={"Authorization": f"Basic {credential}"}
        )
        if status in (200, 201):
            return True
        if status != 401 or "persona" not in headers.get("WWW-Authenticate", "").lower():
            self._raise_for_status(status, body)
            raise BrainAuthenticationError(f"Unexpected authentication response: HTTP {status}")

        location = headers.get("Location")
        if not location:
            raise BrainAuthenticationError("BRAIN requested biometric verification without a challenge URL")
        challenge_url = urljoin(auth_url, location)
        if urlsplit(challenge_url).scheme != "https":
            raise BrainAuthenticationError("BRAIN returned a non-HTTPS biometric challenge URL")

        print("Complete the BRAIN biometric challenge in your browser, then return here:")
        print(challenge_url)
        # Biometric verification is deliberately a human step; this code never automates it.
        self._input("Press Enter after you have completed the challenge: ")

        deadline = time.monotonic() + self._biometric_timeout
        while time.monotonic() < deadline:
            status, _, body = self._request("POST", challenge_url)
            if status == 201:
                return True
            if status not in (200, 202, 401):
                self._raise_for_status(status, body)
                raise BrainAuthenticationError(f"Unexpected biometric response: HTTP {status}")
            time.sleep(min(self._poll_interval, max(0, deadline - time.monotonic())))
        return False

    def request_json(self, method: str, path: str, payload: dict | None = None) -> Any:
        """Make an authenticated JSON request; callers should validate the session first."""
        if not path.startswith("/") or path.startswith("//"):
            raise ValueError("path must be an absolute path on the configured BRAIN host")
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        status, _, response_body = self._request(
            method.upper(), f"{self._base_url}{path}", data=body, headers=headers
        )
        self._raise_for_status(status, response_body)
        if not response_body:
            return None
        try:
            return json.loads(response_body)
        except json.JSONDecodeError as exc:
            raise BrainApiError("BRAIN returned a non-JSON response") from exc

    def _request(
        self,
        method: str,
        url: str,
        *,
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, Any, bytes]:
        request = Request(url, data=data, headers=headers or {}, method=method)
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                return response.status, response.headers, response.read()
        except HTTPError as response:
            with response:
                return response.code, response.headers, response.read()
        except URLError as exc:
            raise BrainApiError(f"BRAIN network request failed: {exc.reason}") from exc

    @staticmethod
    def _raise_for_status(status: int, body: bytes) -> None:
        if not 200 <= status < 300:
            detail = body.decode("utf-8", errors="replace")[:300]
            raise BrainApiError(f"BRAIN returned HTTP {status}: {detail}")

    @staticmethod
    def _prompt_credentials() -> tuple[str, str]:
        email = input("BRAIN email: ").strip()
        password = getpass.getpass("BRAIN password: ")
        return email, password
