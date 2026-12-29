"""The check interface, and the registry checks are added to.

A check is a small object with an id, a question in plain words, and a function
that turns a Context into findings. Adding one is the whole extension story; see
docs/adding-a-check.md for a worked example in under twenty lines.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Optional, Sequence

from ..model import CostToParticipate, Hyperparameters, Snapshot, WeightSimilarity

SEVERITIES = ("info", "low", "medium", "high")
SEVERITY_RANK = {name: rank for rank, name in enumerate(SEVERITIES)}


@dataclass(frozen=True)
class Finding:
    """One thing worth saying about a subnet, with the numbers behind it."""

    check: str
    severity: str
    headline: str
    detail: str = ""
    evidence: Mapping[str, Any] = field(default_factory=dict)
    knob: Optional[str] = None
    knob_value: Optional[str] = None
    action: Optional[str] = None

    def to_json(self) -> dict:
        payload = {
            "check": self.check,
            "severity": self.severity,
            "headline": self.headline,
        }
        if self.detail:
            payload["detail"] = self.detail
        if self.evidence:
            payload["evidence"] = dict(self.evidence)
        if self.knob:
            payload["knob"] = self.knob
            payload["knob_value"] = self.knob_value
        if self.action:
            payload["action"] = self.action
        return payload


@dataclass(frozen=True)
class Context:
    """Everything a check is allowed to see. All of it is read-only data."""

    snapshot: Snapshot
    hyperparameters: Optional[Hyperparameters] = None
    cost: Optional[CostToParticipate] = None
    similarity: Optional[WeightSimilarity] = None

    def knob(self, *names: str) -> tuple[Optional[str], Optional[str]]:
        """Return (name, value) for the first hyperparameter that exists."""
        if self.hyperparameters is None:
            return (None, None)
        for name in names:
            if name in self.hyperparameters.values:
                return (name, str(self.hyperparameters.values[name]))
        return (None, None)


@dataclass(frozen=True)
class Check:
    id: str
    title: str
    question: str
    run: Callable[[Context], Sequence[Finding]]
    needs: tuple[str, ...] = ()

    def __call__(self, context: Context) -> list[Finding]:
        return list(self.run(context))


REGISTRY: dict[str, Check] = {}


def register(check: Check) -> Check:
    if check.id in REGISTRY:
        raise ValueError(f"duplicate check id {check.id!r}")
    REGISTRY[check.id] = check
    return check


def all_checks() -> list[Check]:
    return [REGISTRY[key] for key in sorted(REGISTRY)]


def get(check_id: str) -> Optional[Check]:
    return REGISTRY.get(check_id)
