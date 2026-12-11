"""Simulated Hunter transport for the protocol tests and local demonstration."""

import httpx
from pydantic import SecretStr

from server import run_server
from settings import Settings

KEY = "synthetic-demo-sentinel"
EMAIL = "avery@example.com"


def reply(request: httpx.Request) -> httpx.Response:
    assert request.headers["X-API-KEY"] == KEY and KEY not in str(request.url)
    match request.url.path:
        case "/v2/domain-search":
            assert request.url.params["domain"] == "example.com"
            return httpx.Response(
                200,
                json={
                    "data": {"organization": "Example", "emails": [{"value": EMAIL}]},
                    "meta": {"results": 1},
                },
            )
        case "/v2/email-finder":
            assert request.url.params["first_name"] == "Avery"
            return httpx.Response(
                200,
                json={
                    "data": {
                        "first_name": "Avery",
                        "last_name": "Example",
                        "email": EMAIL,
                        "score": 92,
                    }
                },
            )
        case "/v2/email-verifier":
            email = request.url.params["email"]
            if email == "denied@example.com":
                return httpx.Response(401, text=KEY + email)
            if email == "pending@example.com":
                return httpx.Response(202)
            return httpx.Response(
                200, json={"data": {"email": email, "status": "valid", "score": 98}}
            )
        case _:
            raise AssertionError("Unexpected simulated endpoint.")


if __name__ == "__main__":
    with httpx.Client(transport=httpx.MockTransport(reply), trust_env=False) as http:
        run_server(Settings(api_key=SecretStr(KEY)), http)
