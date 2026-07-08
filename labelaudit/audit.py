"""Audit classification labels stored as JSONL rows.

The auditor loads a JSONL dataset into an in-memory SQLite database so the
grouping logic stays readable while still handling datasets that are awkward
to keep in a plain Python dictionary.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator


class AuditError(ValueError):
    """Raised when a dataset row cannot be audited."""


@dataclass(frozen=True)
class Row:
    """A single labelled text sample."""

    text: str
    label: str
    line_no: int


@dataclass
class AuditReport:
    """Summary produced by :func:`audit`."""

    total_rows: int = 0
    unique_texts: int = 0
    labels: dict[str, int] = field(default_factory=dict)
    rare_labels: dict[str, int] = field(default_factory=dict)
    conflicts: list[dict[str, object]] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {
            "total_rows": self.total_rows,
            "unique_texts": self.unique_texts,
            "labels": dict(sorted(self.labels.items())),
            "rare_labels": dict(sorted(self.rare_labels.items())),
            "conflicts": list(self.conflicts),
        }


SCHEMA = """
CREATE TABLE rows (
    text TEXT NOT NULL,
    label TEXT NOT NULL,
    line_no INTEGER NOT NULL
);
CREATE INDEX rows_by_text ON rows (text);
CREATE INDEX rows_by_label ON rows (label);
"""


def iter_rows(path: str | Path) -> Iterator[Row]:
    """Yield validated rows from a JSONL file, skipping blank lines."""
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_no, raw in enumerate(handle, start=1):
            line = raw.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError as exc:
                raise AuditError(f"line {line_no}: invalid JSON ({exc.msg})") from exc
            if not isinstance(payload, dict):
                raise AuditError(f"line {line_no}: expected a JSON object")
            text = payload.get("text")
            label = payload.get("label")
            if not isinstance(text, str) or not text.strip():
                raise AuditError(f"line {line_no}: missing non-empty text")
            if not isinstance(label, str) or not label.strip():
                raise AuditError(f"line {line_no}: missing non-empty label")
            yield Row(text=text.strip(), label=label.strip(), line_no=line_no)


def audit(rows: Iterable[Row], min_count: int = 20) -> AuditReport:
    """Group rows by label and text, then collect rare and conflicting ones."""
    if min_count < 1:
        raise AuditError("min_count must be >= 1")
    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript(SCHEMA)
        connection.executemany(
            "INSERT INTO rows (text, label, line_no) VALUES (?, ?, ?)",
            ((row.text, row.label, row.line_no) for row in rows),
        )
        total_rows = connection.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
        unique_texts = connection.execute(
            "SELECT COUNT(DISTINCT text) FROM rows"
        ).fetchone()[0]
        label_counts = {
            label: count
            for label, count in connection.execute(
                "SELECT label, COUNT(*) FROM rows GROUP BY label ORDER BY label"
            )
        }
        conflict_rows = connection.execute(
            "SELECT text, COUNT(DISTINCT label) AS label_count, "
            "GROUP_CONCAT(DISTINCT label) AS labels "
            "FROM rows GROUP BY text HAVING label_count > 1 ORDER BY text"
        ).fetchall()
    finally:
        connection.close()
    conflicts = [
        {"text": text, "labels": sorted(labels.split(","))}
        for text, _count, labels in conflict_rows
    ]
    rare = {label: count for label, count in label_counts.items() if count < min_count}
    return AuditReport(
        total_rows=total_rows,
        unique_texts=unique_texts,
        labels=label_counts,
        rare_labels=rare,
        conflicts=conflicts,
    )


def render_report(report: AuditReport, max_conflicts: int = 5) -> str:
    """Render a human readable summary of ``report``."""
    lines = [
        f"rows: {report.total_rows}",
        f"unique texts: {report.unique_texts}",
        f"labels: {len(report.labels)}",
    ]
    if report.rare_labels:
        lines.append("rare labels:")
        ordered = sorted(
            report.rare_labels.items(), key=lambda item: (item[1], item[0])
        )
        for label, count in ordered:
            lines.append(f"  {label}: {count}")
    else:
        lines.append("rare labels: none")
    if report.conflicts:
        lines.append(f"conflicts: {len(report.conflicts)}")
        for item in report.conflicts[:max_conflicts]:
            snippet = str(item["text"])
            if len(snippet) > 60:
                snippet = snippet[:57] + "..."
            labels = ", ".join(item["labels"])
            lines.append(f"  {snippet!r} -> {labels}")
        hidden = len(report.conflicts) - max_conflicts
        if hidden > 0:
            lines.append(f"  ... {hidden} more")
    else:
        lines.append("conflicts: none")
    return "\n".join(lines)
