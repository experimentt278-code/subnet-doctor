"""Orchestration: fetch what the checks need, run them, return one Report."""

from __future__ import annotations

from typing import Iterable, Sequence

from .checks import Context, all_checks, get
from .checks.base import Check, SEVERITY_RANK
from .model import DoctorError
from .report import Report
from .sources import Source


def resolve_checks(ids: Iterable[str] | None) -> list[Check]:
    """Pick the checks to run, in a stable order, or explain which id is unknown."""
    if not ids:
        return all_checks()
    wanted = []
    for check_id in ids:
        check = get(check_id)
        if check is None:
            known = ", ".join(c.id for c in all_checks())
            raise DoctorError(f"unknown check {check_id!r}", hint=f"available checks: {known}")
        wanted.append(check)
    return wanted


def diagnose(source: Source, netuid: int, checks: Sequence[Check] | None = None, *, enrich: bool = True) -> Report:
    """Read the subnet, run the checks, and return the report.

    The metagraph is required: without it there is nothing to diagnose. The three
    enrichments are optional, and a check that needs a missing one says so instead
    of inventing a number.
    """
    snapshot = source.metagraph(netuid)

    hyperparameters = cost = similarity = None
    if enrich:
        hyperparameters = source.hyperparameters(netuid)
        cost = source.cost_to_participate(netuid)
        similarity = source.weight_similarity(netuid)

    context = Context(
        snapshot=snapshot,
        hyperparameters=hyperparameters,
        cost=cost,
        similarity=similarity,
    )

    selected = list(checks) if checks else all_checks()
    findings = []
    for check in selected:
        findings.extend(check(context))

    findings.sort(key=lambda f: (-SEVERITY_RANK.get(f.severity, 0), f.check))

    return Report(
        netuid=snapshot.netuid,
        source=source.name,
        neuron_count=snapshot.neuron_count,
        findings=findings,
        checks_run=[check.id for check in selected],
        captured_at=snapshot.captured_at,
        block_number=snapshot.block_number,
    )
