# Contributing

The most useful contribution is a check. They are small on purpose.

## Add a check

1. Create `src/subnet_doctor/checks/<your_check>.py`.
2. Write a function `run(context) -> list[Finding]`.
3. Register it at the bottom of the file.
4. Record a snapshot that triggers it in `tests/fixtures/`, and add a test.

`docs/adding-a-check.md` has a worked example that fits in twenty lines.

## Rules the checks follow

- **Read the field values, never the permit flag.** `validator_permit` does not
  separate miners from validators on real data (see the feasibility notes in the
  repo history). A check that partitions on it will be confidently wrong.
- **Never invent a number.** If the data a check needs is not in the snapshot or an
  enrichment, say so in an `info` finding instead of estimating.
- **One sentence first.** The headline says what is wrong in plain words; the
  evidence carries the numbers that produced it.
- **Name the knob.** If a hyperparameter would change the finding, say which one and
  what its current value is.

## Tests

```
python -m unittest discover -s tests
```

Every test runs offline against the recorded fixtures. No network in the test suite,
so a check that needs a new surface also needs a new fixture.

## Style

Standard library only in the default install. If a change needs a dependency, it
goes behind an optional extra and the README says so next to the install line.
