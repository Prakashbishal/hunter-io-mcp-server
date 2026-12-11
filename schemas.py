"""MCP argument and Hunter payload models."""

import re
import unicodedata
from typing import Annotated, Literal

import idna
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)


def normalize_domain(value: object) -> str:
    if isinstance(value, str):
        try:
            domain = idna.encode(value.strip(), uts46=True).decode("ascii").lower()
            if re.fullmatch(
                r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
                r"(?:[a-z]{2,63}|xn--[a-z0-9-]{1,59})",
                domain,
            ):
                return domain
        except (idna.IDNAError, UnicodeError):
            pass
    raise ValueError("Enter a hostname such as example.com without a scheme or path.")


def normalize_name(value: str) -> str:
    value = unicodedata.normalize("NFC", value)
    if not any(char.isalpha() for char in value) or any(
        unicodedata.category(char)[0] not in "LM"
        and char not in " .'-\u2019\u2010\u2011"
        for char in value
    ):
        raise ValueError("Use letters, spaces, apostrophes, periods, or hyphens.")
    return value


Domain = Annotated[
    str, Field(min_length=4, max_length=253), BeforeValidator(normalize_domain)
]
PersonName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    AfterValidator(normalize_name),
]
PageLimit = Annotated[int, Field(strict=True, ge=1, le=100)]
PageOffset = Annotated[int, Field(strict=True, ge=0)]


class HiddenInputs(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)


class DomainSearchRequest(HiddenInputs):
    domain: Domain
    limit: PageLimit | None = None
    offset: PageOffset = 0


class FinderRequest(HiddenInputs):
    first_name: PersonName
    last_name: PersonName
    domain: Domain


class VerifierRequest(HiddenInputs):
    email: EmailStr


class DomainSearchResult(BaseModel):
    organization: str | None
    total_results: int
    emails: list[str]


class FinderResult(BaseModel):
    first_name: str | None
    last_name: str | None
    emails: str | None
    confidence: int | None


class VerifierResult(BaseModel):
    email: str
    status: str
    score: int | None


class HunterPayload(HiddenInputs):
    model_config = ConfigDict(strict=True)


class EmailEntry(HunterPayload):
    value: str


class DomainData(HunterPayload):
    organization: str | None
    emails: list[EmailEntry]


class DomainMeta(HunterPayload):
    results: Annotated[int, Field(ge=0)]


class DomainPayload(HunterPayload):
    data: DomainData
    meta: DomainMeta


class FinderData(HunterPayload):
    first_name: str | None = None
    last_name: str | None = None
    email: str | None
    score: int | None = None


class FinderPayload(HunterPayload):
    data: FinderData | None


class VerifierData(HunterPayload):
    email: str
    status: Literal[
        "valid", "invalid", "accept_all", "webmail", "disposable", "unknown"
    ]
    score: int | None


class VerifierPayload(HunterPayload):
    data: VerifierData
