"""Tests for the MCP server: the handshake, the tool list, and the tool calls."""

from __future__ import annotations

import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from subnet_doctor import mcp


class Handshake(unittest.TestCase):
    def test_initialize_names_the_server(self):
        response = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(response["result"]["serverInfo"]["name"], "subnet-doctor")
        self.assertIn("tools", response["result"]["capabilities"])

    def test_initialized_notification_has_no_response(self):
        self.assertIsNone(mcp.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_unknown_method_is_an_error_not_a_crash(self):
        response = mcp.handle({"jsonrpc": "2.0", "id": 7, "method": "does/not/exist"})
        self.assertEqual(response["error"]["code"], -32601)


class Tools(unittest.TestCase):
    def test_tools_list_exposes_the_diagnosis_not_the_data(self):
        response = mcp.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = [tool["name"] for tool in response["result"]["tools"]]
        self.assertEqual(names, ["diagnose_subnet", "list_checks", "explain_finding"])
        self.assertNotIn("get_metagraph", names)

    def test_list_checks_tool(self):
        response = mcp.call_tool("list_checks", {})
        self.assertFalse(response["isError"])
        self.assertIn("weight-copying", response["content"][0]["text"])

    def test_explain_finding_tool(self):
        response = mcp.call_tool("explain_finding", {"check": "registration-economics"})
        self.assertFalse(response["isError"])
        self.assertIn("permit floor", response["content"][0]["text"])

    def test_unknown_check_is_a_tool_error(self):
        response = mcp.call_tool("explain_finding", {"check": "nope"})
        self.assertTrue(response["isError"])

    def test_bad_netuid_is_a_tool_error(self):
        response = mcp.call_tool("diagnose_subnet", {"netuid": "sixty-four"})
        self.assertTrue(response["isError"])


class StdioTransport(unittest.TestCase):
    def test_serve_answers_a_stream_of_requests(self):
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        ]
        stdin = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
        stdout = io.StringIO()
        mcp.serve(stdin, stdout)
        lines = [json.loads(line) for line in stdout.getvalue().strip().splitlines()]
        self.assertEqual(len(lines), 2)  # the notification produces nothing
        self.assertEqual(lines[1]["id"], 2)


if __name__ == "__main__":
    unittest.main()
