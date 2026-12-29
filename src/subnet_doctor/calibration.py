"""Where the severity bands come from.

A severity that fires on almost every subnet is not a signal. These bands are set
from the observed distribution of a recorded sample rather than from intuition, so
"high" means "in the tail of what Bittensor actually looks like", and the absolute
numbers stay in the finding so a reader can see when the network as a whole is in
poor shape even though one subnet is not unusual.

Sample: 40 subnets, live from the keyless Metagraphed API on 29 December 2026,
recorded in tests/fixtures/survey-2026-12-29-n40.json and reproducible with
`python3 scripts/survey.py --out=<file> <netuids...>`. The earlier 15-subnet sample
is kept beside it as tests/fixtures/survey-2026-12-29-n15.json, because the first
bands were set from it and the change is part of the record.

Observed distribution, 40 subnets (subnets at or above each value):

  incentive top-1 share   0.30 -> 32/40   0.50 -> 28/40   0.70 -> 20/40   0.95 -> 14/40
  incentive HHI           0.25 -> 30/40   0.50 -> 23/40   0.70 -> 18/40   0.95 -> 13/40
  near-identical pairs    0.30 -> 35/37   0.50 -> 31/37   0.80 -> 22/37   0.95 -> 18/37
  zero-emission share     0.90 -> 28/40   0.95 -> 27/40   0.98 -> 20/40   0.995 -> 10/40

Two things the larger sample showed that 15 could not. The distributions are heavy at
the top: half the sampled subnets have every validator pair voting identically, so
"high" on weight copying cannot be rarer than that half - it is the tail, not an
outlier. And zero-emission share is nearly bimodal, with a median of 98.4%, which is
why its high band sits at 0.995 and not at 0.9.

Bands are placed on the tail of these counts, not on round numbers, and they will
move as the sample grows. The date and the sample file are the record of what they
were set against.
"""

from __future__ import annotations

SAMPLE_DATE = "2026-12-29"
SAMPLE_SIZE = 40

#: (high, medium, low) cut points, worst first. A value below the low cut is "info".
CONCENTRATION_TOP1 = (0.95, 0.70, 0.30)
CONCENTRATION_HHI = (0.95, 0.70, 0.25)
COPY_SHARE = (0.95, 0.80, 0.30)
ZERO_EMISSION = (0.995, 0.98, 0.90)


def band(value: float, cuts: tuple) -> str:
    """Map a value onto a severity band using the recorded sample's tail."""
    high, medium, low = cuts
    if value >= high:
        return "high"
    if value >= medium:
        return "medium"
    if value >= low:
        return "low"
    return "info"
