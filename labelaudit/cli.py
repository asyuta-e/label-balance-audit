"""Command line interface for the label balance auditor."""

from __future__ import annotations

import argparse
import json
import sys

from labelaudit.audit import AuditError, audit, iter_rows, render_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="labelaudit",
        description=(
            "Audit JSONL classification labels for rare classes and "
            "conflicting duplicates."
        ),
    )
    parser.add_argument("dataset", help="JSONL file with text and label fields")
    parser.add_argument(
        "--min-count",
        type=int,
        default=20,
        metavar="N",
        help="labels with fewer than N rows are rare (default: 20)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the report as JSON instead of text",
    )
    parser.add_argument(
        "--max-conflicts",
        type=int,
        default=5,
        metavar="N",
        help="conflicting texts shown in text mode (default: 5)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit with status 1 when rare labels or conflicts are found",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.min_count < 1:
        parser.error("--min-count must be >= 1")
    if args.max_conflicts < 0:
        parser.error("--max-conflicts must be >= 0")
    try:
        report = audit(iter_rows(args.dataset), min_count=args.min_count)
    except FileNotFoundError:
        print(f"labelaudit: no such file: {args.dataset}", file=sys.stderr)
        return 2
    except AuditError as exc:
        print(f"labelaudit: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report.as_dict(), indent=2, sort_keys=True))
    else:
        print(render_report(report, max_conflicts=args.max_conflicts))
    if args.strict and (report.rare_labels or report.conflicts):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
