"""Command line entry point.

Two rules shape it: every failure is one sentence rather than a traceback, and the
exit code is usable in CI (0 clean, 1 findings at or above --fail-on, 2 the run
could not happen).
"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from . import __version__
from .checks import SEVERITIES, all_checks
from .doctor import diagnose, resolve_checks
from .model import DoctorError
from .sources import DEFAULT_ENDPOINT, build_source

EXIT_CLEAN = 0
EXIT_FINDINGS = 1
EXIT_ERROR = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="subnet-doctor",
        description="Diagnose a Bittensor subnet: what the metagraph means and which knob to turn.",
        epilog="Example: subnet-doctor --netuid 64",
    )
    parser.add_argument("--netuid", type=int, help="subnet to diagnose, e.g. 64")
    parser.add_argument(
        "--source",
        default="metagraphed",
        choices=["metagraphed", "file"],
        help="where the data comes from (default: metagraphed, keyless HTTP API)",
    )
    parser.add_argument(
        "--endpoint",
        default=DEFAULT_ENDPOINT,
        help=f"base URL for the metagraphed source (default: {DEFAULT_ENDPOINT})",
    )
    parser.add_argument("--file", help="snapshot file or directory, used with --source file")
    parser.add_argument("--checks", help="comma-separated check ids to run (default: all)")
    parser.add_argument("--json", action="store_true", help="emit the documented JSON schema instead of text")
    parser.add_argument(
        "--fail-on",
        default="medium",
        choices=[*SEVERITIES, "none"],
        help="exit 1 when a finding is at or above this severity (default: medium)",
    )
    parser.add_argument("--no-enrich", action="store_true", help="skip hyperparameters, cost and similarity fetches")
    parser.add_argument("--timeout", type=float, default=20.0, help="per-request timeout in seconds (default: 20)")
    parser.add_argument("--list-checks", action="store_true", help="print the checks and exit")
    parser.add_argument("--json-schema", action="store_true", help="print the JSON schema of --json output and exit")
    parser.add_argument("--version", action="version", version=f"subnet-doctor {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.json_schema:
        from importlib import resources

        print(resources.files("subnet_doctor").joinpath("schema.json").read_text(encoding="utf-8"))
        return EXIT_CLEAN

    if args.list_checks:
        for check in all_checks():
            print(f"{check.id}\n  {check.title}\n  {check.question}\n")
        return EXIT_CLEAN

    if args.netuid is None:
        parser.print_usage(sys.stderr)
        print(
            "subnet-doctor: --netuid is required; try `subnet-doctor --netuid 64`",
            file=sys.stderr,
        )
        return EXIT_ERROR

    try:
        source = build_source(args.source, endpoint=args.endpoint, path=args.file, timeout=args.timeout)
        checks = resolve_checks(args.checks.split(",") if args.checks else None)
        report = diagnose(source, args.netuid, checks, enrich=not args.no_enrich)
    except DoctorError as exc:
        print(f"subnet-doctor: {exc.sentence}", file=sys.stderr)
        if exc.hint:
            print(f"  hint: {exc.hint}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        print("subnet-doctor: interrupted", file=sys.stderr)
        return EXIT_ERROR

    print(report.to_json_text() if args.json else report.render_text())

    if args.fail_on != "none" and report.at_least(args.fail_on):
        return EXIT_FINDINGS
    return EXIT_CLEAN


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
