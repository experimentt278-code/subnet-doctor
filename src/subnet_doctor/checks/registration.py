"""Check 3: registration economics.

Question: can a new miner realistically enter this subnet and stay, and what does
staying cost compared with what entrants actually earn?

Registration price is the cheap part and the number most people look at. This check
puts it next to the stake needed for a validator permit, the share of miners that
earned nothing, and how long the immunity window lasts.
"""

from __future__ import annotations

from ..calibration import SAMPLE_DATE, SAMPLE_SIZE, ZERO_EMISSION, band
from .base import Check, Context, Finding, register

#: Bittensor targets a 12-second block.
SECONDS_PER_BLOCK = 12.0


def _tao(value: float | None) -> str:
    if value is None:
        return "unknown"
    if value >= 1000:
        return f"{value:,.0f} TAO"
    if value >= 1:
        return f"{value:,.2f} TAO"
    return f"{value:.4f} TAO"


def _hours(blocks: float | None) -> str | None:
    if not blocks:
        return None
    hours = blocks * SECONDS_PER_BLOCK / 3600.0
    if hours >= 48:
        return f"{hours / 24:.1f} days"
    return f"{hours:.1f} hours"


def run(context: Context) -> list[Finding]:
    snapshot = context.snapshot
    cost = context.cost
    immunity = [n for n in snapshot.neurons if n.is_immunity_period]
    burn_uids = [n for n in snapshot.neurons if n.is_burn_uid]

    immunity_period = None
    if context.hyperparameters is not None:
        immunity_period = context.hyperparameters.number("immunity_period")

    if cost is None:
        return [
            Finding(
                check="registration-economics",
                severity="info",
                headline="Cost to participate was not available from this source, so only the snapshot side was checked.",
                detail=(
                    f"{len(immunity)} of {snapshot.neuron_count} neurons are inside the immunity period and "
                    f"{len(burn_uids)} are burn UIDs. Without the cost surface, the entry price is unknown."
                ),
                evidence={
                    "neurons": snapshot.neuron_count,
                    "in_immunity": len(immunity),
                    "burn_uids": len(burn_uids),
                    "immunity_period_blocks": int(immunity_period) if immunity_period else None,
                },
            )
        ]

    zero_pct = cost.zero_emission_pct or 0.0
    miners = cost.miner_uid_count or 0
    permit_floor = cost.validator_permit_floor_tao
    reg_cost = cost.registration_cost_tao

    severity = band(zero_pct, ZERO_EMISSION) if miners >= 10 else "info"

    window = _hours(immunity_period)
    headline = (
        f"Registration costs {_tao(reg_cost)}, but {zero_pct * 100:.1f}% of the {miners} miners here earned "
        f"nothing in the last {cost.days_covered or 28} days."
    )
    detail_parts = [
        f"A validator permit needs about {_tao(permit_floor)} of stake, and earning as a validator needs "
        f"about {_tao(cost.validator_earning_floor_tao)}.",
        f"{cost.never_earned_count or 0} miners never earned once in the window.",
    ]
    if window and immunity_period:
        detail_parts.append(
            f"Immunity lasts {int(immunity_period):,} blocks, roughly {window} at 12-second blocks; "
            f"{len(immunity)} of {snapshot.neuron_count} neurons are inside it right now."
        )
    detail_parts.append(
        f"Severity is relative to {SAMPLE_SIZE} subnets sampled on {SAMPLE_DATE}: a zero-earning share of "
        f"{zero_pct * 100:.1f}% is in the {severity} band for Bittensor."
    )
    if burn_uids:
        noun = "UID is a burn UID" if len(burn_uids) == 1 else "UIDs are burn UIDs"
        detail_parts.append(f"{len(burn_uids)} {noun}, registered only to raise the price for others.")

    knob, knob_value = context.knob("immunity_period", "min_burn_tao")

    return [
        Finding(
            check="registration-economics",
            severity=severity,
            headline=headline,
            detail=" ".join(detail_parts),
            evidence={
                "registration_cost_tao": reg_cost,
                "validator_permit_floor_tao": permit_floor,
                "validator_earning_floor_tao": cost.validator_earning_floor_tao,
                "miner_uid_count": miners,
                "zero_emission_pct": zero_pct,
                "never_earned_count": cost.never_earned_count,
                "median_earning_days": cost.median_earning_days,
                "days_covered": cost.days_covered,
                "immunity_period_blocks": int(immunity_period) if immunity_period else None,
                "neurons_in_immunity": len(immunity),
                "burn_uids": len(burn_uids),
                "neurons": snapshot.neuron_count,
            },
            knob=knob,
            knob_value=knob_value,
            action=(
                "Budget the permit floor rather than the registration price, and expect the immunity window to be "
                "the only earning window unless the miner ranks well enough to hold its UID."
            ),
        )
    ]


register(
    Check(
        id="registration-economics",
        title="Registration economics",
        question="Can a new miner realistically enter this subnet and stay?",
        run=run,
        needs=("metagraph", "cost"),
    )
)
