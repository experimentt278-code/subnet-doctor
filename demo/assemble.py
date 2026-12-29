"""Assemble the narrated demo: cut the picture to the voice, then mux.

Usage: python3 demo/assemble.py <text> <json> <mcp> <nar-dir> <out.mp4>

<text>, <json>, <mcp> are the captured command outputs; <nar-dir> holds
demo-nar-01.wav ... demo-nar-10.wav. Segment lengths come from the clips, so the
picture cannot drift from the voice.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import List

FPS = 12
GAP = 0.45
MIN_SEGMENT = 3.0
LEAD_IN = 0.8


def duration(path: str) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out)


def main() -> int:
    text_path, json_path, mcp_path, nar_dir, out_path = sys.argv[1:6]
    clips = [os.path.join(nar_dir, f"demo-nar-{i:02d}.wav") for i in range(1, 11)]
    missing = [c for c in clips if not os.path.exists(c)]
    if missing:
        print("missing clips:\n  " + "\n  ".join(missing))
        return 2

    lengths = [duration(c) for c in clips]
    starts: List[float] = []
    ends: List[float] = []
    cursor = 0.0
    for index, length in enumerate(lengths):
        seg_len = max(MIN_SEGMENT, length + GAP + (LEAD_IN if index == 0 else 0.0))
        starts.append(cursor)
        ends.append(cursor + seg_len)
        cursor += seg_len

    timing = {
        "clips": clips,
        "lengths": lengths,
        "starts": starts,
        "ends": ends,
        "clip_offsets": [s + (LEAD_IN if i == 0 else 0.0) for i, s in enumerate(starts)],
    }
    with open("/tmp/demo-timing.json", "w") as handle:
        json.dump(timing, handle, indent=2)
    print(f"timeline: {ends[-1]:.1f}s across {len(clips)} beats")

    subprocess.run([
        sys.executable, "demo/render.py", text_path, json_path, "/tmp/demo-picture.mp4", mcp_path,
        "/tmp/demo-timing.json",
    ], check=True)

    inputs: List[str] = []
    filters: List[str] = []
    for index, clip in enumerate(clips):
        inputs.extend(["-i", clip])
        delay_ms = int(round(timing["clip_offsets"][index] * 1000))
        filters.append(f"[{index}:a]adelay={delay_ms}|{delay_ms}[a{index}]")
    mix_inputs = "".join(f"[a{i}]" for i in range(len(clips)))
    filters.append(f"{mix_inputs}amix=inputs={len(clips)}:normalize=0:dropout_transition=0,apad[out]")

    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", *inputs,
        "-filter_complex", ";".join(filters),
        "-map", "[out]", "-t", f"{ends[-1]:.2f}",
        "-ar", "48000", "-ac", "1", "/tmp/demo-audio.wav",
    ], check=True)

    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", "/tmp/demo-picture.mp4", "-i", "/tmp/demo-audio.wav",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest",
        "-movflags", "+faststart", out_path,
    ], check=True)
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
