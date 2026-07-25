import json
import tempfile
import unittest
from pathlib import Path

from labelaudit.audit import AuditError, Row, audit, iter_rows, render_report


def write_dataset(rows):
    handle = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False)
    with handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")
    return Path(handle.name)


class IterRowsTest(unittest.TestCase):
    def test_skips_blank_lines(self):
        path = write_dataset([{"text": "rotate keys", "label": "ops"}])
        with path.open("a", encoding="utf-8") as handle:
            handle.write("\n")
        self.addCleanup(path.unlink)
        rows = list(iter_rows(path))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].line_no, 1)

    def test_rejects_missing_label(self):
        path = write_dataset([{"text": "rotate keys"}])
        self.addCleanup(path.unlink)
        with self.assertRaises(AuditError):
            list(iter_rows(path))


class AuditTest(unittest.TestCase):
    def test_reports_rare_labels(self):
        rows = [
            Row("alpha", "common", 1),
            Row("beta", "common", 2),
            Row("gamma", "rare", 3),
        ]
        report = audit(rows, min_count=2)
        self.assertEqual(report.total_rows, 3)
        self.assertEqual(report.unique_texts, 3)
        self.assertEqual(report.rare_labels, {"rare": 1})
        self.assertEqual(report.conflicts, [])

    def test_detects_conflicting_labels(self):
        rows = [
            Row("restart nginx", "ops", 1),
            Row("restart nginx", "question", 2),
        ]
        report = audit(rows, min_count=1)
        self.assertEqual(len(report.conflicts), 1)
        self.assertEqual(report.conflicts[0]["labels"], ["ops", "question"])

    def test_rejects_bad_min_count(self):
        with self.assertRaises(AuditError):
            audit([], min_count=0)

    def test_render_limits_conflicts(self):
        rows = [Row(f"text {i}", "a", i) for i in range(1, 4)]
        rows += [Row(f"text {i}", "b", i + 10) for i in range(1, 4)]
        report = audit(rows, min_count=1)
        text = render_report(report, max_conflicts=2)
        self.assertIn("conflicts: 3", text)
        self.assertIn("... 1 more", text)
