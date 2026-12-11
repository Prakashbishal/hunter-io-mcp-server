# Offline MCP demonstration

Run `uv run --no-sync python -m scripts.demo_client` after a locked install. The client opens the server over stdio, discovers all three tools, and exchanges JSON-RPC messages sequentially. The server uses HTTPX MockTransport and a synthetic credential.

[Recorded stdio transcript](stdio-transcript.json) includes successful Domain Search, Finder and Verifier calls, pending verification, invalid arguments, and a safe simulated Hunter authentication failure. All responses are simulated. Addresses use the reserved example.com domain.

To explore the same simulated server in a graphical MCP client, configure the virtual environment's Python executable and launch `-m scripts.demo_server` from the checkout directory. Use the project's local protocol client for the reproducible transcript.
