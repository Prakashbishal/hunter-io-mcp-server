"""Hunter REST transport and endpoint result mapping."""

import logging
from time import monotonic
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from schemas import (
    DomainPayload,
    DomainSearchRequest,
    DomainSearchResult,
    FinderPayload,
    FinderRequest,
    FinderResult,
    VerifierPayload,
    VerifierRequest,
    VerifierResult,
)
from settings import Settings

log = logging.getLogger(__name__)
BASE_URL = "https://api.hunter.io/v2"
Payload = TypeVar("Payload", bound=BaseModel)


class HunterError(Exception):
    """An upstream failure with a safe category and user-facing message."""


class HunterClient:
    def __init__(self, settings: Settings, http: httpx.Client) -> None:
        self._settings = settings
        self._http = http

    def _request(
        self, endpoint: str, params: dict[str, str | int], timeout: float
    ) -> httpx.Response:
        started = monotonic()
        category = "unexpected"
        try:
            response = self._http.get(
                f"{BASE_URL}/{endpoint}",
                params=params,
                headers={"X-API-KEY": self._settings.api_key.get_secret_value()},
                timeout=timeout,
                follow_redirects=False,
            )
            status = response.status_code
            error = {
                401: ("authentication", "Hunter rejected the API credential."),
                403: (
                    "rate_limit",
                    "Hunter denied the request. Check the rate limit and access.",
                ),
                429: (
                    "usage_limit",
                    "Hunter usage limit reached. Check your account quota.",
                ),
            }.get(status)
            if error:
                category, message = error
                raise HunterError(message)
            if status >= 500:
                category = "upstream_server"
                raise HunterError("Hunter is temporarily unavailable. Try again later.")
            if not response.is_success:
                category = "upstream_status"
                raise HunterError(f"Hunter returned HTTP {status}.")
            category = f"http_{status}"
            return response
        except httpx.TimeoutException:
            category = "timeout"
            raise HunterError(
                "Hunter did not respond before the request timeout."
            ) from None
        except httpx.RequestError:
            category = "connection"
            raise HunterError(
                "Could not connect to Hunter. Check your network."
            ) from None
        finally:
            log.info(
                "Hunter request endpoint=%s outcome=%s duration_ms=%.0f",
                endpoint,
                category,
                (monotonic() - started) * 1000,
            )

    @staticmethod
    def _parse(response: httpx.Response, model: type[Payload]) -> Payload:
        try:
            return model.model_validate_json(response.content)
        except ValidationError:
            log.warning("Hunter response outcome=invalid_payload")
            raise HunterError("Hunter returned an invalid response.") from None

    def search_domain(self, request: DomainSearchRequest) -> DomainSearchResult:
        params: dict[str, str | int] = {"domain": request.domain}
        if request.limit is not None:
            params["limit"] = request.limit
        if request.offset:
            params["offset"] = request.offset
        response = self._request("domain-search", params, 10)
        payload = self._parse(response, DomainPayload)
        return DomainSearchResult(
            organization=payload.data.organization,
            total_results=payload.meta.results,
            emails=[email.value for email in payload.data.emails],
        )

    def find_person_email(self, request: FinderRequest) -> FinderResult:
        response = self._request(
            "email-finder",
            {
                "domain": request.domain,
                "first_name": request.first_name,
                "last_name": request.last_name,
            },
            10,
        )
        data = self._parse(response, FinderPayload).data
        return FinderResult(
            first_name=data.first_name if data else None,
            last_name=data.last_name if data else None,
            emails=data.email if data else None,
            confidence=data.score if data else None,
        )

    def verify_email(self, request: VerifierRequest) -> VerifierResult:
        response = self._request("email-verifier", {"email": request.email}, 30)
        if response.status_code == 202:
            return VerifierResult(email=request.email, status="pending", score=None)
        if response.status_code == 222:
            raise HunterError(
                "Hunter could not complete verification. Try again later."
            )
        data = self._parse(response, VerifierPayload).data
        return VerifierResult(email=data.email, status=data.status, score=data.score)
