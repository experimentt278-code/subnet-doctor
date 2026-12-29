# Demo narration

Ten lines, one per visual beat. Each line is generated as its own WAV so the audio
can be placed at the exact segment start; the renderer sets each segment's length
from its clip, so picture and voice cannot drift.

Generate with `tools speak` (main agent only), one call per line:

```
tools speak --transcript-file /workspace/subnet-doctor/demo/narration-01.txt --out /downloads/demo-nar-01.wav
```

| # | Segment starts at | Line |
| --- | --- | --- |
| 01 | 0.0s title | This is subnet-doctor. It reads a Bittensor subnet's live metagraph, and tells you what the numbers mean. |
| 02 | 6.5s install | One line to install. No wallet, no key, no node, no config file. |
| 03 | 12.0s first command | One command, against a subnet you already know. |
| 04 | 15.5s output, part 1 | It runs three checks. First, registration economics: registration costs a fraction of a TAO here, but ninety-four percent of the miners earned nothing in the last month. |
| 05 | ~30s output, part 2 | Second, weight copying. Every one of the seventy-eight validator pairs votes near-identically, and commit-reveal is off, so copying costs nothing and cannot be attributed. |
| 06 | ~45s output, part 3 | Third, emission concentration: one miner takes a fifth of the incentive, and the top five take two thirds. |
| 07 | ~58s output, part 4 | Every finding carries the numbers behind it, and the hyperparameter that addresses it. |
| 08 | 64.0s json | The same result as JSON, with a versioned schema. Exit zero when it is clean, one when a finding crosses the threshold, two when the run could not happen. |
| 09 | 68.0s json body | And an MCP server that exposes the diagnosis, so an assistant can answer why a subnet behaves the way it does. |
| 10 | 88.0s card | Read-only by construction. No wallet, no write path. subnet-doctor, on GitHub. |

## Assembly once the WAVs exist

`python3 demo/render.py <text> <json> <out.mp4>` re-renders the picture with segment
lengths driven by the clip durations, and ffmpeg muxes the ten clips at their segment
starts:

```
ffmpeg -i /tmp/demo-silent.mp4 -i /downloads/demo-nar-01.wav ... -filter_complex amix /downloads/subnet-doctor-demo.mp4
```
