import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.demo_client import conversation

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def exchange():
    return conversation()


def test_initialize_and_discover(exchange):
    frames, _ = exchange
    assert frames[1]["result"]["serverInfo"]["name"] == "Hunter-IO-MCP"
    tools = {tool["name"]: tool for tool in frames[2]["result"]["tools"]}
    assert set(tools) == {
        "find_company_emails",
        "find_person_email_tool",
        "verify_professional_email",
    }
    assert tools["find_company_emails"]["inputSchema"]["required"] == ["domain"]
    assert set(tools["find_person_email_tool"]["inputSchema"]["required"]) == {
        "first_name",
        "last_name",
        "domain",
    }
    assert (
        tools["verify_professional_email"]["inputSchema"]["properties"]["email"][
            "format"
        ]
        == "email"
    )
    assert set(tools["verify_professional_email"]["outputSchema"]["properties"]) == {
        "email",
        "score",
        "status",
    }


@pytest.mark.parametrize(
    ("idx", "expected"),
    [
        (
            3,
            {
                "organization": "Example",
                "total_results": 1,
                "emails": ["avery@example.com"],
            },
        ),
        (
            4,
            {
                "first_name": "Avery",
                "last_name": "Example",
                "emails": "avery@example.com",
                "confidence": 92,
            },
        ),
        (5, {"email": "avery@example.com", "status": "valid", "score": 98}),
        (6, {"email": "pending@example.com", "status": "pending", "score": None}),
    ],
)
def test_structured_results(exchange, idx, expected):
    frames, _ = exchange
    result = frames[idx]["result"]
    assert not result.get("isError", False)
    assert result["structuredContent"] == expected


def test_validation_and_errors_are_safe(exchange):
    frames, stderr = exchange
    invalid = frames[7]["result"]
    denied = frames[8]["result"]
    assert invalid["isError"] and "hostname" in invalid["content"][0]["text"]
    assert denied["isError"] and "Hunter rejected" in denied["content"][0]["text"]
    assert "synthetic-demo-sentinel" not in json.dumps(frames) + stderr
    assert "example.com" not in stderr
    assert stderr.count("Hunter request endpoint=") == 5


def test_entry_point_reports_missing_configuration_on_stderr():
    process = subprocess.run(
        [sys.executable, str(ROOT / "server.py")],
        env={**os.environ, "HUNTER_API_KEY": ""},
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert process.returncode == 2
    assert process.stdout == ""
    assert "Set HUNTER_API_KEY" in process.stderr


def test_production_entry_point_discovers_tools_without_network():
    initialize = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "entry-point-test", "version": "1"},
        },
    }
    process = subprocess.run(
        [sys.executable, str(ROOT / "server.py")],
        env={**os.environ, "HUNTER_API_KEY": "synthetic-entry-point-key"},
        input=json.dumps(initialize) + "\n",
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    reply = json.loads(process.stdout)
    assert reply["result"]["serverInfo"]["name"] == "Hunter-IO-MCP"
    assert "tools" in reply["result"]["capabilities"]
    assert "synthetic-entry-point-key" not in process.stderr + process.stdout
