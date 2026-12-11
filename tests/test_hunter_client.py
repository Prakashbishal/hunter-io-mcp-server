import logging
from collections.abc import Callable

import httpx
import pytest
from pydantic import SecretStr

from hunter_client import HunterClient, HunterError
from schemas import DomainSearchRequest, FinderRequest, VerifierRequest
from settings import Settings

KEY = "synthetic-test-sentinel"
DOMAIN = "example.com"
EMAIL = "person@example.com"
DOMAIN_RESULT = {
    "data": {"organization": "Example", "emails": [{"value": EMAIL}]},
    "meta": {"results": 8},
}
FINDER_RESULT = {
    "data": {"first_name": "Avery", "last_name": "Example", "email": EMAIL, "score": 94}
}
VERIFIER_RESULT = {"data": {"email": EMAIL, "status": "valid", "score": 97}}


@pytest.fixture
def make_client() -> Callable:
    clients = []

    def create(handler: Callable) -> HunterClient:
        http = httpx.Client(transport=httpx.MockTransport(handler))
        clients.append(http)
        return HunterClient(Settings(api_key=SecretStr(KEY)), http)

    yield create
    for http in clients:
        http.close()


@pytest.mark.parametrize(
    ("method", "path", "params", "timeout", "payload", "expected", "model"),
    [
        (
            "search_domain",
            "domain-search",
            {"domain": DOMAIN, "limit": "3", "offset": "2"},
            10,
            DOMAIN_RESULT,
            {"organization": "Example", "total_results": 8, "emails": [EMAIL]},
            DomainSearchRequest(domain=DOMAIN, limit=3, offset=2),
        ),
        (
            "find_person_email",
            "email-finder",
            {"domain": DOMAIN, "first_name": "Avery", "last_name": "Example"},
            10,
            FINDER_RESULT,
            {
                "first_name": "Avery",
                "last_name": "Example",
                "emails": EMAIL,
                "confidence": 94,
            },
            FinderRequest(first_name="Avery", last_name="Example", domain=DOMAIN),
        ),
        (
            "verify_email",
            "email-verifier",
            {"email": EMAIL},
            30,
            VERIFIER_RESULT,
            {"email": EMAIL, "status": "valid", "score": 97},
            VerifierRequest(email=EMAIL),
        ),
    ],
)
def test_real_request_construction(
    make_client, method, path, params, timeout, payload, expected, model
):
    def handler(request):
        assert request.method == "GET"
        assert request.url.host == "api.hunter.io"
        assert request.url.path == f"/v2/{path}"
        assert dict(request.url.params) == params
        assert request.headers["X-API-KEY"] == KEY
        assert set(request.extensions["timeout"].values()) == {timeout}
        return httpx.Response(200, json=payload)

    assert getattr(make_client(handler), method)(model).model_dump() == expected


def test_empty_domain_page(make_client):
    def handler(request):
        assert dict(request.url.params) == {"domain": DOMAIN}
        return httpx.Response(
            200,
            json={"data": {"organization": None, "emails": []}, "meta": {"results": 0}},
        )

    result = make_client(handler).search_domain(DomainSearchRequest(domain=DOMAIN))
    assert result.model_dump() == {
        "organization": None,
        "emails": [],
        "total_results": 0,
    }


@pytest.mark.parametrize("data", [None, {"email": None, "score": None}])
def test_no_matching_email(make_client, data):
    client = make_client(lambda _: httpx.Response(200, json={"data": data}))
    result = client.find_person_email(
        FinderRequest(first_name="Avery", last_name="Example", domain=DOMAIN)
    )
    assert result.emails is None and result.confidence is None


def test_pending_verification_is_not_polled(make_client):
    seen = []

    def pending(request):
        seen.append(request)
        return httpx.Response(202)

    result = make_client(pending).verify_email(VerifierRequest(email=EMAIL))
    assert result.model_dump() == {"email": EMAIL, "status": "pending", "score": None}
    assert len(seen) == 1


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (401, "credential"),
        (403, "rate limit"),
        (429, "usage limit"),
        (503, "temporarily unavailable"),
        (400, "HTTP 400"),
        (302, "HTTP 302"),
        (222, "could not complete verification"),
    ],
)
def test_status_redaction(make_client, caplog, status, message):
    with caplog.at_level(logging.INFO, logger="hunter_client"):
        client = make_client(lambda _: httpx.Response(status, text=KEY + EMAIL))
        with pytest.raises(HunterError, match=message) as error:
            client.verify_email(VerifierRequest(email=EMAIL))
    assert KEY not in str(error.value) + caplog.text
    assert EMAIL not in str(error.value)
    assert "endpoint=email-verifier" in caplog.text


@pytest.mark.parametrize(
    ("error_type", "message"),
    [(httpx.ReadTimeout, "timeout"), (httpx.ConnectError, "connect")],
)
def test_network_error_translation(make_client, error_type, message):
    def handler(request):
        raise error_type(KEY + EMAIL, request=request)

    with pytest.raises(HunterError, match=message) as error:
        make_client(handler).verify_email(VerifierRequest(email=EMAIL))
    assert KEY not in str(error.value)
    assert error.value.__suppress_context__


@pytest.mark.parametrize(
    "body", [b"{", b"{}", b'{"data":{"emails":"wrong"},"meta":{"results":"0"}}']
)
def test_invalid_response_never_echoes_body(make_client, body):
    client = make_client(lambda _: httpx.Response(200, content=body))
    with pytest.raises(HunterError, match="invalid response") as error:
        client.search_domain(DomainSearchRequest(domain=DOMAIN))
    assert KEY not in str(error.value)


@pytest.mark.parametrize(
    "payload", [{}, {"data": {"email": 9}}, {"data": {"status": "valid"}}]
)
def test_invalid_verifier_fields(make_client, payload):
    client = make_client(lambda _: httpx.Response(200, json=payload))
    with pytest.raises(HunterError, match="invalid response"):
        client.verify_email(VerifierRequest(email=EMAIL))
