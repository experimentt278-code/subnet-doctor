"""The result object every output mode reads.

The text output, the JSON output and the MCP server all render this one object, so
they cannot drift apart.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Sequence

from .checks.base import Finding, SEVERITIES, SEVERITY_RANK
from .model import SCHEMA_VERSION


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


@dataclass
class Report:
    netuid: int
    source: str
    neuron_count: int
    findings: Sequence[Finding]
    checks_run: Sequence[str]
    captured_at: str | None = None
    block_number: int | None = None
    tool_version: str = "0.1.0"
    generated_at: str = field(default_factory=_now)

    # -- derived ---------------------------------------------------------
    @property
    def highest(self) -> str:
        if not self.findings:
            return "info"
        return max((f.severity for f in self.findings), key=lambda s: SEVERITY_RANK.get(s, 0))

    def above(self, severity: str) -> list[Finding]:
        floor = SEVERITY_RANK.get(severity, 0)
        return [f for f in self.findings if SEVERITY_RANK.get(f.severity, 0) > floor]

    def at_least(self, severity: str) -> list[Finding]:
        floor = SEVERITY_RANK.get(severity, 0)
        return [f for f in self.findings if SEVERITY_RANK.get(f.severity, 0) >= floor]

    def profile(self) -> dict:
        """How many findings sit in each band. This is what separates subnets."""
        counts = {name: 0 for name in SEVERITIES}
        for finding in self.findings:
            counts[finding.severity] = counts.get(finding.severity, 0) + 1
        return counts

    def profile_text(self) -> str:
        counts = self.profile()
        parts = [f"{counts[name]} {name}" for name in reversed(SEVERITIES) if counts.get(name)]
        total = len(self.findings)
        return f"{total} finding(s): " + ", ".join(parts) if parts else "no findings"

    def sorted_findings(self) -> list[Finding]:
        return sorted(self.findings, key=lambda f: (-SEVERITY_RANK.get(f.severity, 0), f.check))

    # -- output ----------------------------------------------------------
    def to_json(self) -> dict:
        return {
            "schema_version": SCHEMA_VERSION,
            "tool": {"name": "subnet-doctor", "version": self.tool_version},
            "generated_at": self.generated_at,
            "subnet": {
                "netuid": self.netuid,
                "neuron_count": self.neuron_count,
                "block_number": self.block_number,
                "captured_at": self.captured_at,
                "source": self.source,
            },
            "summary": {
                "highest_severity": self.highest,
                "profile": self.profile(),
                "profile_text": self.profile_text(),
                "finding_count": len(self.findings),
                "checks_run": list(self.checks_run),
            },
            "findings": [finding.to_json() for finding in self.sorted_findings()],
        }

    def render_text(self) -> str:
        head = (
            f"subnet-doctor {self.tool_version} · netuid {self.netuid} · "
            f"{self.neuron_count} neurons · block {self.block_number if self.block_number is not None else 'unknown'}"
        )
        sub = f"captured {self.captured_at or 'unknown'} · source {self.source}"
        lines = [head, sub, ""]

        findings = self.sorted_findings()
        if not findings:
            lines.append("No findings: every check that ran came back clean.")
        for finding in findings:
            lines.append(f"{finding.severity.upper():<7}{finding.check}")
            lines.append(f"       {finding.headline}")
            if finding.detail:
                lines.append(f"       {finding.detail}")
            if finding.evidence:
                pairs = " ".join(f"{key}={value}" for key, value in finding.evidence.items())
                lines.append(f"       evidence: {pairs}")
            if finding.knob:
                lines.append(f"       knob: {finding.knob} = {finding.knob_value}")
            if finding.action:
                lines.append(f"       do: {finding.action}")
            lines.append("")

        counted = ", ".join(self.checks_run)
        above = len(self.above("info"))
        lines.append(f"{len(self.checks_run)} checks run: {counted}")
        lines.append(f"profile: {self.profile_text()} · highest severity {self.highest}")
        lines.append("severity is relative to the sampled subnets recorded in calibration.py, not an absolute verdict")
        return "\n".join(lines)

    def to_json_text(self) -> str:
        return json.dumps(self.to_json(), indent=2, sort_keys=False)
