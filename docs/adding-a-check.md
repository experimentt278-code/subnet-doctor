# Adding a check

A check answers one question about a subnet and returns findings with the numbers
behind them. This is a complete one, in under twenty lines.

## A worked example: stake concentration

```python
"""Check: does one coldkey hold most of the stake on this subnet?"""

from .base import Check, Context, Finding, register


def run(context: Context) -> list[Finding]:
    snapshot = context.snapshot
    by_coldkey: dict[str, float] = {}
    for neuron in snapshot.neurons:
        by_coldkey[neuron.coldkey] = by_coldkey.get(neuron.coldkey, 0.0) + neuron.stake_tao

    total = sum(by_coldkey.values())
    if total <= 0:
        return [Finding(check="stake-concentration", severity="info",
                        headline="No stake in this snapshot.")]

    coldkey, largest = max(by_coldkey.items(), key=lambda item: item[1])
    share = largest / total
    return [Finding(
        check="stake-concentration",
        severity="high" if share >= 0.5 else "medium" if share >= 0.3 else "info",
        headline=f"One coldkey holds {share:.0%} of the stake on this subnet.",
        evidence={"coldkey": coldkey, "share": round(share, 6), "coldkeys": len(by_coldkey)},
        knob="max_validators",
        knob_value=str(context.hyperparameters.get("max_validators")) if context.hyperparameters else None,
    )]


register(Check(
    id="stake-concentration",
    title="Stake concentration",
    question="Does one coldkey hold most of the stake on this subnet?",
    run=run,
    needs=("metagraph",),
))
```

Then import it in `src/subnet_doctor/checks/__init__.py` so it registers:

```python
from . import concentration, registration, stake_concentration, weight_copying  # noqa: F401
```

## What the pieces mean

- `Context` carries the snapshot plus three optional enrichments: `hyperparameters`,
  `cost` and `similarity`. Any of them may be `None` (an offline snapshot has only
  the metagraph), so a check that needs one must say what it did not run rather than
  guess.
- `Finding.evidence` is the numbers. Keep keys short and stable; scripts read them.
- `Finding.knob` and `knob_value` name the hyperparameter that would change the
  finding, and its current value. Use `context.knob("a", "b")` to fall back across
  names.
- `needs` documents which surfaces the check reads. It is documentation, not
  enforcement.

## Test it

Record a snapshot that triggers the finding into `tests/fixtures/` (the fixtures in
this repo were captured from the keyless Metagraphed API), then assert both the
severity and the evidence:

```python
def test_stake_concentration_flags_a_whale(self):
    report = diagnose(source(), 64)
    finding = next(f for f in report.findings if f.check == "stake-concentration")
    self.assertIn(finding.severity, {"medium", "high"})
```

If the check can be wrong in a way that looks right, write the regression first. The
three shipped checks each have one: `tests/test_checks.py` pins the permit-flag
partition, the empty-payload shape and the incentive arithmetic.
