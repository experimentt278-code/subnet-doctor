"""Check 2: weight copying and validator clustering.

Question: are the validators voting in lockstep, so that consensus is manufactured
rather than earned?

A metagraph snapshot carries one scalar per neuron, not the full weight matrix, so
this check reads the subnet's weight-similarity surface from the same source. When
that surface is unavailable (an offline snapshot, for example) the check says so
instead of guessing.
"""

from __future__ import annotations

from ..calibration import COPY_SHARE, SAMPLE_DATE, SAMPLE_SIZE, band
from .base import Check, Context, Finding, register


def run(context: Context) -> list[Finding]:
    similarity = context.similarity

    if similarity is None:
        return [
            Finding(
                check="weight-copying",
                severity="info",
                headline="Weight similarity was not available from this source, so this check did not run.",
                detail=(
                    "It needs the subnet's weight-similarity surface, which the metagraphed source fetches "
                    "alongside the metagraph. A single offline snapshot does not carry it."
                ),
            )
        ]

    if similarity.validator_count < 3 or similarity.pair_count == 0:
        return [
            Finding(
                check="weight-copying",
                severity="info",
                headline=(
                    f"Only {similarity.validator_count} validator(s) set weights here, so there are no pairs to compare."
                ),
                detail="Weight copying needs at least three validators before it can be told apart from agreement.",
                evidence={
                    "validator_count": similarity.validator_count,
                    "pair_count": similarity.pair_count,
                },
            )
        ]

    share = similarity.near_identical_share
    pairs = similarity.near_identical_pairs
    total_pairs = similarity.pair_count
    mean_cosine = similarity.mean_cosine

    severity = band(share, COPY_SHARE) if similarity.validator_count >= 5 else "info"

    pct = f"{share * 100:.0f}%"
    if share >= 0.999:
        headline = (
            f"Every validator pair here votes near-identically: {pairs} of {total_pairs} pairs at cosine "
            f">= {similarity.threshold}. Consensus on this subnet is manufactured, not earned."
        )
    elif share > 0:
        headline = (
            f"{pct} of validator pairs vote near-identically ({pairs} of {total_pairs} at cosine "
            f">= {similarity.threshold})."
        )
    else:
        headline = f"No validator pair votes near-identically ({total_pairs} pairs compared)."

    commit_reveal, commit_reveal_value = context.knob("commit_reveal_enabled")
    if commit_reveal and str(commit_reveal_value).lower() in {"false", "0"}:
        detail = (
            f"commit_reveal_enabled is {commit_reveal_value} on this subnet, so weights are published in the clear "
            "before they are scored: copying costs the copier nothing and cannot be attributed on chain."
        )
        action = "Turning on commit-reveal weights is the direct fix; until then, treat this subnet's consensus as one voice."
    else:
        detail = (
            f"commit_reveal_enabled is {commit_reveal_value}. Severity is relative to {SAMPLE_SIZE} subnets "
            f"sampled on {SAMPLE_DATE}. Identical weights with commit-reveal on mean the "
            "validators are running the same strategy or the same code, not that they read each other's weights."
        )
        action = "Check whether the clustered validators share a coldkey or an operator before treating them as independent."

    return [
        Finding(
            check="weight-copying",
            severity=severity,
            headline=headline,
            detail=detail,
            evidence={
                "validator_count": similarity.validator_count,
                "pair_count": total_pairs,
                "near_identical_pairs": pairs,
                "near_identical_share": round(share, 6),
                "threshold": similarity.threshold,
                "mean_cosine": mean_cosine,
                "median_cosine": similarity.median_cosine,
            },
            knob=commit_reveal,
            knob_value=commit_reveal_value,
            action=action,
        )
    ]


register(
    Check(
        id="weight-copying",
        title="Weight copying and validator clustering",
        question="Are validators voting in lockstep, so consensus is manufactured rather than earned?",
        run=run,
        needs=("metagraph", "similarity"),
    )
)
