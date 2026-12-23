from .ports import Authenticator


class SessionRequiredError(RuntimeError):
    """Raised when interactive authentication is required or unsuccessful."""


class SessionManager:
    def __init__(self, authenticator: Authenticator) -> None:
        self._authenticator = authenticator

    def ensure_authenticated(self) -> None:
        if self._authenticator.is_session_valid():
            return
        if not self._authenticator.reauthenticate_interactively():
            raise SessionRequiredError(
                "Authentication was not completed; pause the workflow and retry after login."
            )
        if not self._authenticator.is_session_valid():
            raise SessionRequiredError(
                "The session is still invalid after interactive authentication."
            )
