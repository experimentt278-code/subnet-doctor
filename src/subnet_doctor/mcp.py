"""An MCP server that exposes the diagnosis, not the data.

Metagraphed already serves metagraph data over MCP (https://api.metagraph.sh/mcp).
Duplicating that would add nothing. What does not exist anywhere is a tool that
answers "why is my subnet behaving like this", so the three tools here wrap the
check runner: diagnose_subnet, list_checks and explain_finding.

Run it with:  subnet-doctor-mcp
It speaks newline-delimited JSON-RPC on stdin/stdout, the stdio MCP transport.
"""

from __future__ import annotations

import json
import sys
from typing import Any, Mapping, Optional, Sequence, TextIO

from . import __version__
from .checks import all_checks, get
from .doctor import diagnose, resolve_checks
from .model import DoctorError
from .sources import DEFAULT_ENDPOINT, build_source

PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict] = [
    {
        "name": "diagnose_subnet",
        "description": (
            "Diagnose a Bittensor subnet from live data: emission and incentive concentration, "
            "weight copying between validators, and registration economics. Returns ranked "
            "findings with the numbers behind each one and the hyperparameter that addresses it."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "netuid": {"type": "integer", "description": "the subnet to diagnose, e.g. 64"},
                "checks": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "check ids to run; omit for all",
                },
                "endpoint": {
                    "type": "string",
                    "description": f"base URL of the data source (default {DEFAULT_ENDPOINT})",
                },
            },
            "required": ["netuid"],
        },
    },
    {
        "name": "list_checks",
        "description": "List the checks subnet-doctor can run, with the question each one answers.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "explain_finding",
        "description": "Explain one check: what it measures, how to read it, and what to change.",
        "inputSchema": {
            "type": "object",
            "properties": {"check": {"type": "string", "description": "check id, e.g. weight-copying"}},
            "required": ["check"],
        },
    },
]

EXPLANATIONS = {
    "emission-concentration": (
        "Measures how much of a subnet's incentive goes to one UID and how concentrated the earning field is. "
        "A high Herfindahl index or a single miner above half of all incentive means the field is not competing. "
        "Read it with weight-copying: concentration is usually a symptom of identical weights. "
        "The knobs that address it are max_weight_limit_ratio (how much weight one validator may put on one UID) "
        "and kappa_ratio."
    ),
    "weight-copying": (
        "Compares the validators' weight vectors pairwise. A high near-identical share means consensus is being "
        "manufactured: either validators copy each other's weights or they run the same strategy. "
        "With commit_reveal_enabled false, copying is free and unattributable on chain. "
        "The direct fix is enabling commit-reveal weights; the diagnostic follow-up is checking whether the "
        "clustered validators share a coldkey or operator."
    ),
    "registration-economics": (
        "Puts the registration price next to what entrants actually earn: the stake needed for a validator permit, "
        "the share of miners that earned nothing, and the immunity window. A cheap registration with a high "
        "zero-emission share means entering is easy and earning is not. Budget the permit floor, not the "
        "registration price. The knobs are immunity_period and min_burn_tao/max_burn_tao."
    ),
}


def _text_result(text: str) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": False}


def _error_result(text: str) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": True}


def call_tool(name: str, arguments: Mapping[str, Any]) -> dict:
    """Run one tool call. Returns an MCP result object, never raises."""
    try:
        if name == "list_checks":
            lines = []
            for check in all_checks():
                lines.append(f"{check.id}\n  {check.title}\n  {check.question}")
            return _text_result("\n\n".join(lines))

        if name == "explain_finding":
            check_id = str(arguments.get("check", ""))
            check = get(check_id)
            if check is None:
                known = ", ".join(c.id for c in all_checks())
                return _error_result(f"unknown check {check_id!r}; available: {known}")
            body = EXPLANATIONS.get(check_id, check.question)
            return _text_result(f"{check.id} — {check.title}\n\n{body}")

        if name == "diagnose_subnet":
            netuid = arguments.get("netuid")
            if not isinstance(netuid, int):
                return _error_result("diagnose_subnet needs an integer netuid")
            endpoint = str(arguments.get("endpoint") or DEFAULT_ENDPOINT)
            wanted = arguments.get("checks") or None
            checks = resolve_checks([str(item) for item in wanted]) if wanted else None
            source = build_source("metagraphed", endpoint=endpoint)
            report = diagnose(source, netuid, checks)
            return _text_result(report.render_text())

        return _error_result(f"unknown tool {name!r}")
    except DoctorError as exc:
        hint = f" ({exc.hint})" if exc.hint else ""
        return _error_result(f"{exc.sentence}{hint}")
    except Exception as exc:  # a tool call must never take the server down
        return _error_result(f"the tool failed: {exc}")


def handle(request: Mapping[str, Any]) -> Optional[dict]:
    """Handle one JSON-RPC request. Returns None for notifications."""
    method = request.get("method")
    request_id = request.get("id")
    params = request.get("params") or {}

    if method == "initialize":
        result = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "subnet-doctor", "version": __version__},
        }
    elif method in ("notifications/initialized", "initialized"):
        return None
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(name, str):
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32602, "message": "tools/call needs a name"}}
        result = call_tool(name, arguments)
    else:
        if request_id is None:
            return None
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32601, "message": f"method not found: {method}"},
        }

    if request_id is None:
        return None
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def serve(stdin: TextIO = None, stdout: TextIO = None) -> None:
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except ValueError:
            stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}) + "\n")
            stdout.flush()
            continue
        response = handle(request)
        if response is not None:
            stdout.write(json.dumps(response) + "\n")
            stdout.flush()


def main() -> int:
    serve()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
