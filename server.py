"""Local Hunter MCP stdio entry point."""

import logging
import sys
from contextlib import contextmanager
from typing import Iterator

import httpx
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import EmailStr

from hunter_client import HunterClient, HunterError
from schemas import (
    Domain,
    DomainSearchRequest,
    DomainSearchResult,
    FinderRequest,
    FinderResult,
    PageLimit,
    PageOffset,
    PersonName,
    VerifierRequest,
    VerifierResult,
)
from settings import ConfigurationError, Settings


@contextmanager
def translate_hunter_error() -> Iterator[None]:
    try:
        yield
    except HunterError as exc:
        raise ToolError(str(exc)) from None


def create_server(client: HunterClient) -> MCPServer[None]:
    server: MCPServer[None] = MCPServer("Hunter-IO-MCP")

    @server.tool()
    def find_company_emails(
        domain: Domain, limit: PageLimit | None = None, offset: PageOffset = 0
    ) -> DomainSearchResult:
        """Find professional email addresses associated with a company domain."""
        with translate_hunter_error():
            return client.search_domain(
                DomainSearchRequest(domain=domain, limit=limit, offset=offset)
            )

    @server.tool()
    def find_person_email_tool(
        first_name: PersonName, last_name: PersonName, domain: Domain
    ) -> FinderResult:
        """Find a person's professional email using their name and company domain."""
        with translate_hunter_error():
            return client.find_person_email(
                FinderRequest(first_name=first_name, last_name=last_name, domain=domain)
            )

    @server.tool()
    def verify_professional_email(email: EmailStr) -> VerifierResult:
        """Check an email address using Hunter's Email Verifier."""
        with translate_hunter_error():
            return client.verify_email(VerifierRequest(email=email))

    return server


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr)
    # Transport and SDK traces can include request URLs or raw tool arguments.
    for namespace in ("httpx", "httpcore", "mcp"):
        logging.getLogger(namespace).setLevel(logging.CRITICAL + 1)


def run_server(settings: Settings, http: httpx.Client) -> None:
    configure_logging()
    create_server(HunterClient(settings, http)).run(transport="stdio")


def main() -> int:
    try:
        settings = Settings.load()
    except ConfigurationError as exc:
        print(f"Hunter MCP configuration error: {exc}", file=sys.stderr)
        return 2
    with httpx.Client(trust_env=False) as http:
        run_server(settings, http)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
