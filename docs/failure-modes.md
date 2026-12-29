# Failure modes, and the sentence each one prints

A tool that prints a traceback at a stranger is a tool they close. Every failure here
is one sentence, a hint, and exit code 2. The checks still run when an enrichment is
missing: a check says what it could not do instead of inventing a number.

| What happened | What you see | Exit |
| --- | --- | --- |
| The netuid does not exist, or is too new to have a snapshot | `no snapshot for netuid 9999; it may not exist or may be new` | 2 |
| The endpoint cannot be reached (DNS, offline, wrong host) | `could not reach https://api.metagraph.sh (...)` | 2 |
| The endpoint rate limits the run | `the endpoint is rate limiting this run (HTTP 429); retry after N seconds` | 2 |
| A non-200 the API does not explain | `the endpoint answered HTTP 503 for /api/v1/...` | 2 |
| The endpoint answers, but not with JSON | `the endpoint answered with something that is not JSON for ...` | 2 |
| The payload is JSON but not a metagraph | `the metagraph payload has no neuron list` | 2 |
| A check id that does not exist | `unknown check 'nope'` plus the list of real ones | 2 |
| No `--netuid` | usage line plus `--netuid is required; try subnet-doctor --netuid 64` | 2 |
| Findings at or above `--fail-on` (default `medium`) | the report, then exit 1 | 1 |
| A clean run | the report, exit 0 | 0 |

## The one that is easy to get wrong

An unknown netuid is **not** an HTTP error upstream: the API answers `200` with an
empty neuron list, a null `captured_at` and a null `block_number`. Trusting the
status code would report "this subnet has no neurons" for a netuid that does not
exist. So the payload decides, and `tests/test_checks.py` pins that behaviour with
the recorded payload.

## Enrichments that go missing

The metagraph is required. Hyperparameters, cost-to-participate and weight
similarity are not: `--no-enrich` skips them, and an offline snapshot carries none
of them. In that case:

- `weight-copying` returns an `info` finding saying the check did not run, and why.
- `registration-economics` reports what the snapshot does show (immunity, burn UIDs)
  and says the entry price is unknown.
- `emission-concentration` is unaffected: it needs only the metagraph.

## Rate limits

The free tier allows 500 requests a minute; one diagnosis is three. A run against
many subnets should be paced; `--timeout` bounds each request and a `429` stops the
run with the sentence above rather than retrying silently.
