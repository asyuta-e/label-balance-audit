import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from labelaudit.cli import main


def write_dataset(rows):
    handle = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False)
    with handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")
    return Path(handle.name)


class CliTest(unittest.TestCase):
    def test_text_report(self):
        path = write_dataset(
            [
                {"text": "rotate keys", "label": "ops"},
                {"text": "restart nginx", "label": "ops"},
            ]
        )
        self.addCleanup(path.unlink)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main([str(path), "--min-count", "2"])
        self.assertEqual(code, 0)
        self.assertIn("rows: 2", buffer.getvalue())
        self.assertIn("rare labels: none", buffer.getvalue())

    def test_json_report(self):
        path = write_dataset([{"text": "rotate keys", "label": "ops"}])
        self.addCleanup(path.unlink)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main([str(path), "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(buffer.getvalue())
        self.assertEqual(payload["total_rows"], 1)
        self.assertEqual(payload["labels"], {"ops": 1})

    def test_missing_file_exits_two(self):
        buffer = io.StringIO()
        with redirect_stderr(buffer):
            code = main(["/nonexistent/train.jsonl"])
        self.assertEqual(code, 2)
        self.assertIn("no such file", buffer.getvalue())
