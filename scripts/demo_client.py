"""Run a local MCP conversation using only simulated Hunter requests."""

import json
import subprocess
import sys
from pathlib import Path
from queue import Queue
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]


def conversation() -> tuple[dict[int, dict], str]:
    messages = [
        {
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "local-demo", "version": "1.0"},
            },
        },
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/list"},
    ]
    calls = [
        ("find_company_emails", {"domain": " EXAMPLE.COM ", "limit": 1}),
        (
            "find_person_email_tool",
            {"first_name": "Avery", "last_name": "Example", "domain": "example.com"},
        ),
        ("verify_professional_email", {"email": "avery@example.com"}),
        ("verify_professional_email", {"email": "pending@example.com"}),
        ("find_company_emails", {"domain": "https://example.com"}),
        ("verify_professional_email", {"email": "denied@example.com"}),
    ]
    messages.extend(
        {"id": idx, "method": "tools/call", "params": {"name": name, "arguments": args}}
        for idx, (name, args) in enumerate(calls, 3)
    )
    frames = {}
    diagnostics = []
    with subprocess.Popen(
        [sys.executable, "-m", "scripts.demo_server"],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    ) as process:
        assert process.stdin and process.stdout and process.stderr
        output: Queue[str] = Queue()
        streams = [
            Thread(
                target=lambda: [output.put(line) for line in process.stdout],
                daemon=True,
            ),
            Thread(target=lambda: diagnostics.extend(process.stderr), daemon=True),
        ]
        for reader in streams:
            reader.start()
        try:
            for message in messages:
                process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
                process.stdin.flush()
                if "id" in message:
                    frame = json.loads(output.get(timeout=10))
                    assert frame.get("jsonrpc") == "2.0"
                    assert frame.get("id") == message["id"]
                    frames[frame["id"]] = frame
            process.stdin.close()
            assert process.wait(timeout=10) == 0
        finally:
            if process.poll() is None:
                process.kill()
            for reader in streams:
                reader.join(timeout=10)
        assert output.empty(), "Unexpected extra stdout after the MCP responses."
    return frames, "".join(diagnostics)


if __name__ == "__main__":
    frames, _ = conversation()
    print(
        json.dumps(
            {
                "source": "Simulated Hunter responses via HTTPX MockTransport",
                "messages": [frames[key] for key in sorted(frames)],
            },
            indent=2,
        )
    )
