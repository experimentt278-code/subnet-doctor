# subnet-doctor

A read-only diagnosis for a Bittensor subnet. One command reads the live metagraph and says what the
numbers mean: who is taking the emissions, whether the validators are voting in lockstep, and what it
actually costs a new miner to enter and stay.

No wallet. No key. No node. No config file. Nothing to fund.

## Install

```bash
pip install subnet-doctor
```

## First run

```bash
subnet-doctor --netuid 64
```

```text
subnet-doctor 0.1.0 · netuid 64 · 256 neurons · block 9827441
captured 2026-12-29T08:42:24.000Z · source metagraphed

HIGH   registration-economics
       Registration costs 0.0005 TAO, but 93.8% of the 243 miners here earned nothing in the last 28 days.
       A validator permit needs about 56.13 TAO of stake, and earning as a validator needs about 127.00 TAO. 224
       miners never earned once in the window. Immunity lasts 5,000 blocks, roughly 16.7 hours at 12-second
       blocks; 0 of 256 neurons are inside it right now. 1 UID is a burn UID, registered only to raise the price
       for others.
       evidence: registration_cost_tao=0.0005 validator_permit_floor_tao=56.132025794195805 validator_earning_floor_tao=126.99856245108315 miner_ui ...
       knob: immunity_period = 5000
       do: Budget the permit floor rather than the registration price, and expect the immunity window to be the
       only earning window unless the miner ranks well enough to hold its UID.

HIGH   weight-copying
       Every validator pair here votes near-identically: 78 of 78 pairs at cosine >= 0.99. Consensus on this
       subnet is manufactured, not earned.
       commit_reveal_enabled is False on this subnet, so weights are published in the clear before they are
       scored: copying costs the copier nothing and cannot be attributed on chain.
       evidence: validator_count=13 pair_count=78 near_identical_pairs=78 near_identical_share=1.0
       threshold=0.99 mean_cosine=1.0 median_cosine=1.0
       knob: commit_reveal_enabled = False
       do: Turning on commit-reveal weights is the direct fix; until then, treat this subnet's consensus as one
       voice.

INFO   emission-concentration
       One miner takes 20.0% of all incentive on this subnet (uid 207), and the top 5 take 65.0% of it.
       15 of 256 neurons earned incentive in this snapshot. Herfindahl index over those neurons is 0.108 (1.0
       would be a single earner). Incentive sums to 0.999924 and emission to 295.201647 TAO.
       evidence: earning_neurons=15 neurons=256 top1_uid=207 top1_hotkey=5CSa1rZAzh8Nf9nT9wMBghE6DPzTFoEdWZaRXD6mdVBkVJhw top1_incentive_share=0.19 ...
       knob: max_weight_limit_ratio = 1
       do: Compare the top UID's weights against the other validators (the weight-copying check does this), then
       look at max_weight_limit_ratio: it caps how much weight one validator may put on a single UID.

3 checks run: emission-concentration, registration-economics, weight-copying
2 finding(s) above info · highest severity high
```

That is a live run against subnet 64, 2.5 seconds after a cold start, with no credentials of any kind.

## What it is for

The data layer for Bittensor is solved: Metagraphed indexes every subnet, SubnetStats and a handful of
dashboards chart it, and the SDK spins up a local chain. What none of them does is tell you what a number
means. `subnet-doctor` is the interpretation layer: a fixed set of checks that map to known failure modes,
each printing a plain sentence, the numbers behind it, and the hyperparameter that addresses it.

## The three checks

| Check | Question it answers | What it reads |
| --- | --- | --- |
| `emission-concentration` | Is one hotkey taking a disproportionate share of incentive and emission? | metagraph |
| `weight-copying` | Are the validators voting in lockstep, so consensus is manufactured rather than earned? | metagraph + weight similarity |
| `registration-economics` | Can a new miner realistically enter this subnet and stay? | metagraph + cost to participate |

Each check is a plugin: `id`, `title`, `question`, and a `run(context)` function. Adding one is under
twenty lines and documented in [`docs/adding-a-check.md`](docs/adding-a-check.md).

Checks read the field values (`incentive`, `emission_tao`, `stake_tao`, `voting_weight`) and never the
`validator_permit` flag. That flag does not partition miners from validators on real data: on subnet 1
most incentive sits on permit-holders, on subnet 18 none of it does. A test pins that, so nobody
"simplifies" a check back into a wrong partition later.

## Severity is relative to Bittensor, not absolute

A severity that fires on almost every subnet is not a signal. The bands come from a recorded sample of
40 subnets captured on 29 December 2026 (`tests/fixtures/survey-2026-12-29-n40.json`, reproducible with
`python3 scripts/survey.py --out=<file> <netuids...>`; the earlier 15-subnet sample is kept beside it as
history), so "high" means "in the tail of what Bittensor actually looks like". The absolute numbers are always printed next to the severity: 93.8% of miners earning nothing is
common enough to be `low` for Bittensor and still worth reading.

The summary is a profile, not a maximum: `3 finding(s): 1 high, 1 low, 1 info`. That profile is what separates
one subnet from another, and `--fail-on` still works against the worst band for CI.

## JSON, for scripts and CI

```bash
subnet-doctor --netuid 64 --json
```

`schema_version` is part of the output, the schema ships with the package, and `--json-schema` prints it:

```bash
subnet-doctor --json-schema
```

Exit codes make it usable as a gate:

| Code | Meaning |
| --- | --- |
| 0 | ran, nothing at or above `--fail-on` (default `medium`) |
| 1 | ran, findings at or above `--fail-on` |
| 2 | the run could not happen, with a sentence explaining why |

## MCP server, for AI assistants

```bash
subnet-doctor-mcp
```

Speaks the stdio MCP transport and exposes the diagnosis, not the data: `diagnose_subnet`,
`list_checks`, `explain_finding`. Metagraphed already serves the metagraph over MCP; what it cannot
answer is "why is my subnet behaving like this", which is what these three tools do.

Add it to a client that speaks MCP:

```json
{
  "mcpServers": {
    "subnet-doctor": { "command": "subnet-doctor-mcp" }
  }
}
```

## Data sources

- **metagraphed** (default): the keyless Metagraphed REST API. One diagnosis is three requests, well
  inside the free tier's 500 a minute. No key, no node, no Docker.
- **file**: a recorded snapshot, or a directory of them, so the tool runs offline and the tests run
  without a network. `subnet-doctor --netuid 64 --source file --file tests/fixtures`

The direct subtensor-RPC adapter is the documented next source: it needs a websocket client, so it goes
behind an optional extra rather than into the one-line install. The Bittensor SDK is deliberately not a
dependency; it is the heaviest possible way to prove interoperability and it would put the install at
risk for no gain.

## Failure modes

Every failure is one sentence, a hint, and exit code 2. Never a traceback. The full table, including the
one that is easy to get wrong (an unknown netuid answers HTTP 200 upstream), is in
[`docs/failure-modes.md`](docs/failure-modes.md).

```text
$ subnet-doctor --netuid 9999
subnet-doctor: no snapshot for netuid 9999; it may not exist or may be new
  hint: try another netuid, or check the subnet list at /api/v1/subnets
```

## Demo and pitch

- [PITCH.md](PITCH.md): what it is, who pays for it, and why the diagnosis layer is the missing piece.
- [`demo/`](demo/): the renderer and assembly scripts for the 82-second walkthrough, plus the narration
  script. The picture is generated from real captured output and re-timed to whatever narration clips
  are supplied, so the voice can be swapped without redoing the visual work.

## Tests

```bash
python -m unittest discover -s tests
```

32 tests, all offline, against snapshots recorded on 29 Dec 2026 from the keyless API for subnets 64, 1,
18 and a netuid that does not exist. The fixtures are real chain data, not invented shapes, which is how
the permit-flag problem and the empty-payload problem were found in the first place.

## Pre-existing work

None. Everything in this repository was written between 26 December 2026 and January 2027 and the commit
history shows it arriving. No code from any earlier project is copied in. Third-party libraries are
dependencies and are credited; the metagraph snapshots in `tests/fixtures/` are public chain data used as
inputs, not our output.

## License

MIT. See [LICENSE](LICENSE).
