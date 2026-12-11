# Hunter.io MCP Integration Server

[![Verify](https://github.com/Prakashbishal/hunter-io-mcp-server/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/Prakashbishal/hunter-io-mcp-server/actions/workflows/verify.yml)
[![Coverage: 99.59%](https://img.shields.io/badge/coverage-99.59%25-brightgreen)](https://github.com/Prakashbishal/hunter-io-mcp-server/actions/runs/48682837327)

A local Python server that lets an MCP client search a company domain, find a professional email by name, and verify an email through Hunter's REST API v2. It gives MCP clients three typed operations so they can work with Hunter results without assembling HTTP requests or managing API credentials themselves.

This is an independent stdio integration for local clients. Hunter also offers an [official hosted MCP service](https://hunter.io/api-documentation#mcp-server) with its own tools and authentication options.

## Install and configure

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then clone the repository.

```sh
git clone https://github.com/Prakashbishal/hunter-io-mcp-server.git
cd hunter-io-mcp-server
uv sync --locked --no-dev --python 3.12
```

Windows and Linux are verified with Python 3.12 and 3.13. macOS has not been tested.

| Shell | Create local configuration | Run the stdio server |
|---|---|---|
| PowerShell | `Copy-Item .env.example .env` | `.\.venv\Scripts\python.exe server.py` |
| Linux | `cp .env.example .env` | `./.venv/bin/python server.py` |

Set `HUNTER_API_KEY` in the process environment or in the project-local `.env`. An explicitly set environment value takes precedence, including an empty value, which fails startup. The project locates `.env` beside the source independently of the client's working directory. Hunter's documented public test value is `test-api-key`. It returns canned data through the remote API. The [local demo](docs/demo/README.md) uses simulated HTTP responses and runs offline.

### Connect an MCP client

For VS Code, add a stdio server to your user MCP configuration. Replace both paths with absolute paths from your checkout.

```json
{
  "servers": {
    "hunter-local": {
      "type": "stdio",
      "command": "C:/path/to/hunter-io-mcp-server/.venv/Scripts/python.exe",
      "args": ["C:/path/to/hunter-io-mcp-server/server.py"]
    }
  }
}
```

On Linux, use the virtual environment's `.venv/bin/python`. For clients using `mcpServers`, put the same `command` and `args` into that client's server entry. The server waits for JSON-RPC input over stdin. Use the client's tool list to verify the connection.

## Tools

| Tool | Arguments | Structured output |
|---|---|---|
| `find_company_emails` | `domain`, optional integer `limit` (1 to 100), optional integer `offset` (0 or greater) | `organization` (string or null), `total_results` (integer), `emails` (array of strings) |
| `find_person_email_tool` | `first_name`, `last_name`, `domain` | `first_name`, `last_name`, and `emails` (strings or null), `confidence` (integer or null) |
| `verify_professional_email` | `email` | `email` and `status` (strings), `score` (integer or null) |

Domains are trimmed and normalized to lowercase IDNA ASCII. Provide a hostname without a scheme or path. Names are trimmed, must contain a Unicode letter, and support spaces, periods, apostrophes, and common hyphens. Email arguments are validated with Pydantic's `EmailStr`.

Domain Search returns a single page. `total_results` is Hunter's reported total across pages. Omitting `limit` uses Hunter's default. Pagination depends on account access. Finder keeps the original scalar `emails` field for compatibility. A no-match result has `emails: null`. A pending verification is a structured success with `status: "pending"` and `score: null`. Call the tool again later if the result is needed.

These structured examples come from a simulated MCP session.

```json
[
  {"organization":"Example","total_results":1,"emails":["avery@example.com"]},
  {"first_name":"Avery","last_name":"Example","emails":"avery@example.com","confidence":92},
  {"email":"pending@example.com","status":"pending","score":null}
]
```

## Errors and security

Invalid arguments fail before HTTP. Expected upstream failures return MCP tool errors with safe messages. Authentication failures, rate limits, usage limits, connection failures, timeouts, and upstream server errors have distinct messages. Invalid JSON or a mismatched response structure produces an invalid-response error. Hunter's HTTP 222 verifier response asks the caller to try again later. The client never automatically retries or polls.

The server sends its credential to Hunter over HTTPS using `X-API-KEY`. Transport diagnostics and SDK trace logging are suppressed so request URLs, headers, and tool arguments stay out of application logs. Application diagnostics use stderr and include only the endpoint, outcome, and elapsed time. Stdout is reserved for MCP JSON-RPC. Contact data appears in tool results and is visible to the calling client. Review the client's handling of those results before using account data.

See the [architecture and request sequence](docs/architecture.md) and [Hunter API documentation](https://hunter.io/api-documentation).

## Verify locally

```sh
uv sync --locked --all-groups
uv run --no-sync ruff check server.py hunter_client.py schemas.py settings.py scripts tests
uv run --no-sync mypy
uv run --no-sync pytest --cov=settings --cov=schemas --cov=hunter_client --cov=server --cov-branch --cov-report=term-missing
uv pip check
uv run --no-sync pip-audit
uv run --no-sync python scripts/scan_history.py
uv run --no-sync python -m scripts.demo_client
```

GitHub Actions is configured for fresh locked installs, lint and format checks, type and syntax checks, tests with branch coverage, a dependency vulnerability audit, and a full reachable-history scan. Local and CI tests use synthetic credentials and MockTransport in place of paid Hunter requests. The [verified release run](https://github.com/Prakashbishal/hunter-io-mcp-server/actions/runs/48682837327) passed 62 tests on each of the four matrix jobs, with 99.59% combined statement and branch coverage across the application modules. See [the verification workflow](.github/workflows/verify.yml).

## Troubleshooting and limitations

- **Server exits during startup.** Check the executable and script paths. Set a nonblank credential in the client's process environment or the repository's `.env`.
- **Tool returns a rate or usage error.** Check Hunter's account limits and try again when appropriate. A higher domain offset may require eligible account access.
- **Verifier returns pending or unknown.** Pending means Hunter is still working. Unknown is an upstream result. Verification scores are estimates and do not guarantee delivery.
- **Client cannot connect.** Check its stderr diagnostics and confirm it is using stdio. HTTP hosting, automatic retries, and third-party client setup beyond the documented configuration are outside this implementation.

The [development record](docs/development.md) documents the published baseline. A license is pending the repository owner's decision.
