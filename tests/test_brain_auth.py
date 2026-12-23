import io
import json
import unittest
from email.message import Message
from urllib.error import HTTPError

from alpha_pipeline.brain_auth import BrainAuthenticator


class FakeResponse:
    def __init__(self, status: int, body: bytes = b"", headers: Message | None = None) -> None:
        self.status = status
        self.code = status
        self._body = body
        self.headers = headers or Message()

    def read(self) -> bytes:
        return self._body

    def geturl(self) -> str:
        return "https://api.worldquantbrain.com/authentication"

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeOpener:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append(request)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class BrainAuthenticatorTests(unittest.TestCase):
    def test_expired_session_runs_manual_persona_challenge(self) -> None:
        challenge_headers = Message()
        challenge_headers["WWW-Authenticate"] = 'Persona realm="BRAIN"'
        challenge_headers["Location"] = "/authentication/persona"
        unauthorized = HTTPError(
            "https://api.worldquantbrain.com/authentication",
            401,
            "Unauthorized",
            challenge_headers,
            io.BytesIO(b""),
        )
        opener = FakeOpener([unauthorized, FakeResponse(201)])
        prompts = []
        auth = BrainAuthenticator(
            credentials_provider=lambda: ("person@example.com", "not-a-real-password"),
            input_fn=lambda prompt: prompts.append(prompt) or "",
            opener=opener,
        )

        self.assertTrue(auth.reauthenticate_interactively())
        self.assertEqual(len(prompts), 1)
        self.assertEqual(opener.requests[0].method, "POST")
        self.assertTrue(opener.requests[0].get_header("Authorization").startswith("Basic "))
        self.assertIsNone(opener.requests[1].get_header("Authorization"))
        self.assertEqual(opener.requests[1].full_url, "https://api.worldquantbrain.com/authentication/persona")

    def test_session_validity_uses_expiry_from_authentication_endpoint(self) -> None:
        opener = FakeOpener([FakeResponse(200, json.dumps({"token": {"expiry": 90}}).encode())])
        auth = BrainAuthenticator(opener=opener)
        self.assertTrue(auth.is_session_valid())


if __name__ == "__main__":
    unittest.main()
