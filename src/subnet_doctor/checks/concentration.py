"""Check 1: emission and incentive concentration.

Question: is one hotkey taking a disproportionate share of this subnet's incentive
and emission, and how concentrated is the field relative to itself?

Computed from the field values (incentive, emission_tao) and never from the
validator_permit flag. The flag does not partition miners from validators on real
data: on netuid 1 most incentive sits on permit-holders, on netuid 18 none of it
does. See tests/test_no_permit_partition.py.
"""

from __future__ import annotations

from typing import Sequence

from ..calibration import CONCENTRATION_HHI, CONCENTRATION_TOP1, SAMPLE_DATE, SAMPLE_SIZE, band
from .base import Check, Context, Finding, register


def _shares(values: Sequence[float]) -> list[float]:
    total = sum(values)
    if total <= 0:
        return []
    return sorted((value / total for value in values if value > 0), reverse=True)


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def run(context: Context) -> list[Finding]:
    snapshot = context.snapshot
    earning = snapshot.earning()

    if not earning:
        return [
            Finding(
                check="emission-concentration",
                severity="info",
                headline="No neuron earned incentive in this snapshot, so there is nothing to concentrate.",
                detail="An empty earning field is normal on a subnet that is not yet producing, or on a snapshot taken during a transition.",
                evidence={"neurons": snapshot.neuron_count, "incentive_sum": round(snapshot.incentive_total(), 6)},
            )
        ]

    shares = _shares([n.incentive for n in earning])
    total = sum(n.incentive for n in earning)
    ranked = sorted(earning, key=lambda n: n.incentive, reverse=True)
    top = ranked[0]
    top1 = shares[0]
    top_n = min(5, len(shares))
    top5 = sum(shares[:top_n])
    hhi = sum(share * share for share in shares)

    emission_shares = _shares([n.emission_tao for n in snapshot.neurons])
    emission_hhi = sum(share * share for share in emission_shares)

    # severity is relative to the recorded sample; the numbers below stay absolute
    severity = max(
        band(top1, CONCENTRATION_TOP1),
        band(hhi, CONCENTRATION_HHI),
        key=lambda name: ("info", "low", "medium", "high").index(name),
    )

    headline = (
        f"One miner takes {_pct(top1)} of all incentive on this subnet "
        f"(uid {top.uid}), and the top {top_n} take {_pct(top5)} of it."
    )
    detail = (
        f"{len(earning)} of {snapshot.neuron_count} neurons earned incentive in this snapshot. "
        f"Herfindahl index over those neurons is {hhi:.3f} (1.0 would be a single earner). "
        f"Incentive sums to {total:.6f} and emission to {snapshot.emission_total():.6f} TAO. "
        f"Severity is relative to {SAMPLE_SIZE} subnets sampled on {SAMPLE_DATE}: "
        f"a top-1 share of {_pct(top1)} is in the {severity} band for Bittensor."
    )
    knob, knob_value = context.knob("max_weight_limit_ratio", "max_weights_limit", "kappa_ratio")

    action = (
        "Compare the top UID's weights against the other validators (the weight-copying check does this), "
        "then look at max_weight_limit_ratio: it caps how much weight one validator may put on a single UID."
    )

    return [
        Finding(
            check="emission-concentration",
            severity=severity,
            headline=headline,
            detail=detail,
            evidence={
                "earning_neurons": len(earning),
                "neurons": snapshot.neuron_count,
                "top1_uid": top.uid,
                "top1_hotkey": top.hotkey,
                "top1_incentive_share": round(top1, 6),
                "top_incentive_share": round(top5, 6),
                "top_n": top_n,
                "incentive_hhi": round(hhi, 6),
                "emission_hhi": round(emission_hhi, 6),
                "incentive_sum": round(total, 6),
                "emission_sum_tao": round(snapshot.emission_total(), 6),
            },
            knob=knob,
            knob_value=knob_value,
            action=action,
        )
    ]


register(
    Check(
        id="emission-concentration",
        title="Emission and incentive concentration",
        question="Is one hotkey taking a disproportionate share of incentive and emission?",
        run=run,
        needs=("metagraph",),
    )
)
