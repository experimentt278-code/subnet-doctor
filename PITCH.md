# subnet-doctor — pitch

**One line:** the missing interpretation layer for Bittensor subnets. Point it at a netuid and it
tells you what the numbers mean, who is winning the emissions, and which hyperparameter to turn.

Track 2, Developer Tools & Infrastructure. Live at
[github.com/experimentt278-code/subnet-doctor](https://github.com/experimentt278-code/subnet-doctor).

## The problem, with today's numbers

The data layer for Bittensor is solved and crowded: Metagraphed indexes every subnet, SubnetStats and
several dashboards chart it, the SDK spins up a local chain, `TestSubnet` orchestrates operations.
What none of them does is tell you what a number means.

Two runs of the tool on 29 December 2026 make the gap concrete:

- **Subnet 64.** Registration costs 0.0005 TAO, but 93.8% of its 243 miners earned nothing in 28 days.
  A validator permit needs about 56 TAO of stake and earning as a validator needs about 127 TAO. All
  78 validator pairs vote at cosine 1.0, and commit-reveal is off, so copying is free and unattributable.
- **Subnet 18.** Same tool, different diagnosis: concentration is high (one miner takes 63% of
  incentive), but only 17% of validator pairs vote alike, and registration costs 1.0 TAO.

A miner reading a dashboard sees "93.8%" and does not know whether to leave, restake, or change
strategy. A subnet owner sees identical validators and does not know that commit-reveal is the switch.
That translation is the product.

Severity is relative, not absolute, and that is deliberate. Across 40 subnets sampled on 29 December,
93.8% of miners earning nothing turned out to be ordinary for Bittensor, so a tool that calls it "high"
on every subnet tells nobody anything. The bands are set from the observed distribution of that sample,
the sample and its date are recorded in the code, and each finding still prints the absolute numbers, so
a reader can see both that the network is in poor shape and which subnet is unusual within it.

Across those 40 subnets the three checks produced 17 high / 4 medium / 11 low / 8 info on weight copying,
14/6/12/8 on concentration and 9/12/7/12 on registration, and the profiles separate subnets the raw figures
do not: one comes back clean on all three checks, another is in the worst band on all three.

## What ships today

- A one-line install and one command: `subnet-doctor --netuid 64`. No wallet, no key, no node, no
  config. Three seconds against live data.
- Three checks that map to known failure modes: emission and incentive concentration, weight copying
  and validator clustering, registration economics. Each prints a sentence, the numbers behind it, and
  the hyperparameter that addresses it.
- `--json` with a versioned schema, and exit codes that make it a CI gate.
- An MCP server (`subnet-doctor-mcp`) exposing the diagnosis to AI assistants, so a builder can ask
  "why did my emissions drop" in their editor.
- 32 offline tests over real recorded snapshots, because a diagnostic that is confidently wrong is
  worse than none.

## Who pays, and for what

Three buyers, in the order they feel the pain:

1. **Subnet teams (the core buyer).** A team running a subnet needs to know whether its incentive
   mechanism is doing what it designed. Today that is a spreadsheet and a hunch. They pay for
   scheduled checks, alerting, and a history they can show a launchpad or an investor.
2. **Miners and validators deciding where to deploy capital.** They pay for the answer to "is this
   subnet worth entering, and what does staying cost" before they spend 56 TAO on a permit.
3. **Incubators and launchpads** (Bitstarter-style programmes) doing diligence on the subnets they
   take on. They pay per subnet reviewed, not per seat.

## Business model

Open core, deliberately. The CLI, the checks and the JSON schema stay MIT and free: they are the
distribution and the credibility. Revenue comes from what a hosted service does better than a
laptop:

- **Hosted checks and alerts**, per subnet per month, paid in USDC. A subnet team that wants to know
  the moment its validator set collapses into lockstep is buying monitoring, not software.
- **History and comparison**, because "concentration is 0.42 today" only means something next to the
  last ninety days and next to peer subnets.
- **Diligence reports** for incubators, priced per subnet.

No token, no points, no airdrop. The tool has to be worth money on its own before anything else is
on the table.

## Go-to-market

The first users are the ones already looking at this data and finding it mute.

1. **Ship where Bittensor developers already are**: the Bittensor Discord and forum, subnet team
   channels, and the HackQuest and Bitstarter communities this hackathon reaches. The launch artefact
   is not a blog post, it is a diagnosis of a real subnet posted where its team will see it.
2. **MCP distribution**, because it is the cheapest install path that exists: one line in a client
   config and the assistant can diagnose a subnet. That puts the tool inside the editor of every
   builder using an MCP-capable assistant, with no marketing spend.
3. **Publish the checks as a public good.** Each check gets a written definition and a recorded
   example. Subnet teams argue about definitions constantly; being the reference for "what does
   healthy look like" is how a tool becomes default.
4. **Convert on alerts.** Free CLI to diagnose on demand, paid when they want to be told.

## Competition and why this is different

| What exists | What it does | Why it is not this |
| --- | --- | --- |
| Metagraphed | keyless API + MCP over subnet data | supplies data; we are a customer of it, not a competitor |
| SubnetStats, subnetscope, subnetpulse | dashboards, holders, trade flow | shows numbers, does not interpret them |
| SDK `TestSubnet`, localnet, simnet | spin up and orchestrate a chain | development, not diagnosis of a live subnet |
| Generic monitoring (Grafana, Prometheus) | charts anything | needs someone to decide what to chart and what it means |

The defensible part is not the data or the maths. It is the opinionated set of checks, the thresholds,
and the mapping from a finding to a hyperparameter, which is knowledge that compounds as more subnets
are diagnosed.

## Why Bittensor specifically

Bittensor's product is its incentive mechanism. Every subnet is an experiment in mechanism design,
and the failure modes (concentration, copied weights, uneconomic entry) are properties of the mechanism
itself, not of any one application. That makes the diagnosis layer reusable across every subnet on the
network, and it is the reason a generic monitoring tool cannot do this job.

## Milestones

- **Now (submitted).** CLI, three checks, JSON schema, MCP server, 32 tests, public repo, 82-second demo.
- **Q1 2027.** Three more checks (incentive collapse across epochs, stake concentration and its effect
  on consensus weight, configured-versus-actual divergence). Prometheus exporter. Hosted run history.
- **Q2 2027.** Paid alerts, per subnet per month in USDC. First three subnet teams paying.
- **Q3 2027.** Diligence reports for one incubator; the check set published as a reference standard.

## Risks, stated plainly

- **Metagraphed could add interpretation.** They are a data company with an MCP server; if they ship
  opinions, our differentiation narrows. Mitigation: our checks are open and portable, and the tool
  works against any source that implements four reads.
- **Subnet teams may not pay for diagnosis.** Possible. That is why the free CLI is the distribution
  and the paid product is alerting, which is a different budget line.
- **The checks could be wrong.** This is the risk that matters. Mitigation is in the repository: every
  check has a recorded fixture and a test, the permit-flag partition bug was found on real data before
  it shipped, and the tool says "this check did not run" rather than estimating when its data is
  missing.

## What we would want from Bitstarter

Not money. Access: five subnet teams willing to have their subnet diagnosed in public, and one
incubator willing to use the output in diligence. That is the fastest route to knowing whether the
alerting product is real.
