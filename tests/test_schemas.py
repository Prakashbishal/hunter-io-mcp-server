import pytest
from pydantic import ValidationError

from schemas import DomainSearchRequest, FinderRequest, VerifierRequest


@pytest.mark.parametrize(
    ("value", "normalized"),
    [(" EXAMPLE.com ", "example.com"), ("b\u00fccher.de", "xn--bcher-kva.de")],
)
def test_domain_normalization(value: str, normalized: str) -> None:
    assert DomainSearchRequest(domain=value).domain == normalized


@pytest.mark.parametrize(
    "value",
    [
        "https://example.com",
        "a..com",
        "example.com/path",
        "localhost",
        "-bad.example",
        "192.0.2.1",
        "a" * 64 + ".com",
    ],
)
def test_domain_rejection(value: str) -> None:
    with pytest.raises(ValidationError, match="hostname"):
        DomainSearchRequest(domain=value)


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 101}, {"limit": "2"}, {"offset": -1}, {"offset": True}],
)
def test_invalid_pagination(params: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        DomainSearchRequest.model_validate({"domain": "example.com", **params})


def test_names_and_email_normalize() -> None:
    request = FinderRequest(
        first_name="  Anne-Marie ", last_name="O\u2019Neill", domain="example.com"
    )
    assert (request.first_name, request.last_name) == ("Anne-Marie", "O\u2019Neill")
    assert VerifierRequest(email=" user@EXAMPLE.COM ").email == "user@example.com"


@pytest.mark.parametrize("value", [" ", "123", "A123", "A\nB", "A/B", "A" * 101])
def test_invalid_name(value: str) -> None:
    with pytest.raises(ValidationError):
        FinderRequest(first_name=value, last_name="Doe", domain="example.com")


@pytest.mark.parametrize("value", ["@", "user", "user@localhost"])
def test_invalid_email(value: str) -> None:
    with pytest.raises(ValidationError):
        VerifierRequest(email=value)
