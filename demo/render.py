"""Render the subnet-doctor demo as an mp4, from real command output.

Silent by design: the narration track is produced separately and muxed in, so this
file stays a pure renderer. Captions are burned in, so the video also works muted.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from typing import List

from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720
FPS = 12
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SANS_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

BG = (13, 17, 23)
BAR = (22, 27, 34)
FG = (201, 209, 217)
DIM = (110, 118, 129)
GREEN = (63, 185, 80)
RED = (248, 81, 73)
YELLOW = (210, 153, 34)
BLUE = (88, 166, 255)
WHITE = (240, 246, 252)

FONT = ImageFont.truetype(MONO, 17)
FONT_SM = ImageFont.truetype(MONO, 15)
FONT_TITLE = ImageFont.truetype(SANS_BOLD, 44)
FONT_SUB = ImageFont.truetype(SANS, 22)
FONT_CAP = ImageFont.truetype(SANS, 24)
FONT_CAP_SM = ImageFont.truetype(SANS, 19)

COL_W = 100


def wrap(text: str, width: int = COL_W) -> List[str]:
    if not text:
        return [""]
    out, cur = [], ""
    for word in text.split(" "):
        candidate = (cur + " " + word) if cur else word
        if len(candidate) > width:
            out.append(cur)
            cur = word
        else:
            cur = candidate
    out.append(cur)
    return out


@dataclass
class Segment:
    kind: str
    start: float
    end: float
    lines: List[str]
    caption: str = ""
    title: str = ""
    subtitle: str = ""


def build_segments(text_out: str, json_out: str, mcp_out: str) -> List[Segment]:
    segments: List[Segment] = []
    segments.append(Segment(kind="title", start=0.0, end=6.5, lines=[],
                            title="subnet-doctor",
                            subtitle="A read-only diagnosis for a Bittensor subnet"))
    segments.append(Segment(kind="terminal", start=6.5, end=12.0,
                            lines=["$ pip install subnet-doctor",
                                   "Successfully installed subnet-doctor-0.1.0"],
                            caption="One line to install. No wallet, no key, no node, no config."))
    segments.append(Segment(kind="terminal", start=12.0, end=15.5,
                            lines=["$ subnet-doctor --netuid 64"],
                            caption="One command against a subnet you already know."))
    body = [line for line in text_out.splitlines() if line.strip()]
    wrapped: List[str] = []
    for line in body:
        wrapped.extend(wrap(line))

    # split the run into: header, one block per finding, and the closing summary
    sev = ("HIGH", "MEDIUM", "LOW", "INFO")
    first_finding = next((i for i, l in enumerate(wrapped) if l.strip().startswith(sev)), len(wrapped))
    trailing_at = next((i for i, l in enumerate(wrapped) if l.strip().startswith("3 checks run")), len(wrapped))
    if trailing_at < first_finding:
        trailing_at = len(wrapped)

    header = wrapped[:first_finding]
    region = wrapped[first_finding:trailing_at]
    trailing = wrapped[trailing_at:]

    finding_blocks: List[List[str]] = [[]]
    for line in region:
        if line.strip().startswith(sev) and finding_blocks[-1]:
            finding_blocks.append([])
        finding_blocks[-1].append(line)
    while len(finding_blocks) < 3:
        finding_blocks.append([])
    if len(finding_blocks) > 3:
        extra = finding_blocks[3:]
        finding_blocks = finding_blocks[:3]
        for block in extra:
            finding_blocks[2].extend(block)

    groups = [header + finding_blocks[0], finding_blocks[1], finding_blocks[2], trailing]

    segments.append(Segment(kind="terminal", start=15.5, end=30.0, lines=groups[0],
                            caption="Three checks run against the live metagraph. First: registration economics."))
    segments.append(Segment(kind="terminal", start=30.0, end=42.0, lines=groups[1],
                            caption="Second: weight copying between validators."))
    segments.append(Segment(kind="terminal", start=42.0, end=52.0, lines=groups[2],
                            caption="Third: emission and incentive concentration."))
    segments.append(Segment(kind="terminal", start=52.0, end=60.0, lines=groups[3],
                            caption="Every finding carries the numbers behind it and the knob that addresses it."))
    jlines = ["$ subnet-doctor --netuid 64 --json | head -14"]
    jlines += [wrap(line)[0] for line in json_out.splitlines()[:13]]
    segments.append(Segment(kind="terminal", start=60.0, end=70.0, lines=jlines,
                            caption="The same result as JSON, with a versioned schema. Exit 0 clean, 1 findings, 2 the run could not happen."))
    mcp_lines = [wrap(line) for line in mcp_out.splitlines()]
    flat = [piece for group in mcp_lines for piece in group]
    segments.append(Segment(kind="terminal", start=70.0, end=82.0, lines=flat,
                            caption="An MCP server exposes the diagnosis, so an assistant can answer why a subnet behaves this way."))
    segments.append(Segment(kind="card", start=82.0, end=90.0, lines=[],
                            title="github.com/experimentt278-code/subnet-doctor",
                            subtitle="Three checks · JSON schema · MCP server · 32 offline tests"))
    return segments


def draw_title(draw: ImageDraw.ImageDraw, seg: Segment) -> None:
    draw.text((70, 250), seg.title, font=FONT_TITLE, fill=WHITE)
    draw.text((70, 320), seg.subtitle, font=FONT_SUB, fill=DIM)
    draw.line((70, 370, 450, 370), fill=GREEN, width=3)


def draw_card(draw: ImageDraw.ImageDraw, seg: Segment) -> None:
    draw.text((70, 280), "subnet-doctor", font=FONT_SUB, fill=DIM)
    draw.text((70, 320), seg.title, font=FONT_SUB, fill=BLUE)
    draw.text((70, 370), seg.subtitle, font=FONT_CAP_SM, fill=DIM)


def draw_terminal(draw: ImageDraw.ImageDraw, seg: Segment, t: float, progress: float) -> None:
    draw.rectangle((0, 0, W, 34), fill=BAR)
    for i, colour in enumerate((RED, YELLOW, GREEN)):
        draw.ellipse((18 + i * 22, 11, 30 + i * 22, 23), fill=colour)
    draw.text((W // 2 - 90, 8), "subnet-doctor — demo", font=FONT_SM, fill=DIM)

    total = len(seg.lines)
    if total == 0:
        return
    reveal = min(1.0, progress / 0.5)
    visible = max(1, int(round(reveal * total)))
    shown = seg.lines[:visible][-26:]

    y = 58
    for line in shown:
        stripped = line.strip()
        colour = FG
        if stripped.startswith("$"):
            colour = GREEN
        elif stripped.startswith("HIGH"):
            colour = RED
        elif stripped.startswith("MEDIUM"):
            colour = YELLOW
        elif stripped.startswith("INFO"):
            colour = BLUE
        elif stripped.startswith("LOW"):
            colour = DIM
        elif stripped.startswith("evidence:"):
            colour = DIM
        elif stripped.startswith("knob:") or stripped.startswith("do:"):
            colour = (139, 148, 158)
        elif stripped.startswith("captured") or stripped.startswith("subnet-doctor "):
            colour = DIM
        draw.text((24, y), line, font=FONT, fill=colour)
        y += 22

    if int(t * 2) % 2 == 0:
        draw.rectangle((24, y + 2, 34, y + 20), fill=FG)


def caption(draw: ImageDraw.ImageDraw, text: str) -> None:
    if not text:
        return
    draw.rectangle((0, H - 62, W, H), fill=(6, 9, 13))
    draw.text((24, H - 46), text, font=FONT_CAP, fill=(220, 226, 232))


def frame_at(segments: List[Segment], t: float) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    for seg in segments:
        if seg.start <= t < seg.end:
            progress = (t - seg.start) / max(0.001, (seg.end - seg.start))
            if seg.kind == "title":
                draw_title(draw, seg)
            elif seg.kind == "card":
                draw_card(draw, seg)
            else:
                draw_terminal(draw, seg, t, progress)
            caption(draw, seg.caption)
            break
    return img


def main() -> int:
    text_out = open(sys.argv[1], encoding="utf-8").read()
    json_out = open(sys.argv[2], encoding="utf-8").read()
    mcp_out = open(sys.argv[4], encoding="utf-8").read() if len(sys.argv) > 4 else ""
    out_path = sys.argv[3]

    segments = build_segments(text_out, json_out, mcp_out)
    timing_path = sys.argv[5] if len(sys.argv) > 5 else None
    if timing_path:
        timing = json.load(open(timing_path))
        for segment, start, end in zip(segments, timing["starts"], timing["ends"]):
            segment.start, segment.end = start, end
    duration = segments[-1].end
    frames_dir = "/tmp/sd_frames"
    shutil.rmtree(frames_dir, ignore_errors=True)
    os.makedirs(frames_dir, exist_ok=True)

    total = int(duration * FPS)
    for index in range(total):
        frame_at(segments, index / FPS).save(f"{frames_dir}/f{index:05d}.png")

    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-framerate", str(FPS), "-i", f"{frames_dir}/f%05d.png",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
        "-movflags", "+faststart", out_path,
    ], check=True)
    print(f"wrote {out_path} ({total} frames, {duration:.0f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
