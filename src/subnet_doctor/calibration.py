"""Where the severity bands come from.

A severity that fires on almost every subnet is not a signal. These bands are set
from the observed distribution of a recorded sample rather than from intuition, so
"high" means "in the tail of what Bittensor actually looks like", and the absolute
numbers stay in the finding so a reader can see when the network as a whole is in
poor shape even though one subnet is not unusual.

Sample: 15 subnets, live from the keyless Metagraphed API on 29 December 2026,
recorded in tests/fixtures/survey-2026-12-29.json and reproducible with
`python3 scripts/survey.py <netuids...>`.

Observed distribution (share of subnets at or above each value):

  incentive top-1 share   0.25 -> 11/15   0.50 -> 9/15   0.90 -> 5/15   1.00 -> 4/15
  incentive HHI           0.20 -> 11/15   0.30 -> 10/15  0.50 -> 8/15   0.90 -> 5/15
  near-identical pairs    0.30 -> 8/15    0.60 -> 8/15   0.80 -> 9/15   1.00 -> 7/15
  zero-emission share     0.85 -> 14/15   0.95 -> 13/15  0.99 -> 6/15

Bands are placed so that "high" lands on roughly the worst fifth of the sample and
"medium" on the next fifth. They will move as the sample grows; the date and the
sample file are the record of what they were set against.
"""

from __future__ import annotations

SAMPLE_DATE = "2026-12-29"
SAMPLE_SIZE = 15

#: (high, medium, low) cut points, worst first. A value below the low cut is "info".
CONCENTRATION_TOP1 = (0.90, 0.50, 0.25)
CONCENTRATION_HHI = (0.50, 0.30, 0.20)
COPY_SHARE = (0.95, 0.80, 0.30)
ZERO_EMISSION = (0.99, 0.95, 0.85)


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
