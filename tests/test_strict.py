import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from labelaudit.cli import main


def write_dataset(rows):
    handle = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False)
    with handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")
    return Path(handle.name)


class StrictModeTest(unittest.TestCase):
    def test_strict_flags_conflicts(self):
        path = write_dataset(
            [
                {"text": "restart nginx", "label": "ops"},
                {"text": "restart nginx", "label": "question"},
            ]
        )
        self.addCleanup(path.unlink)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main([str(path), "--min-count", "1", "--strict"])
        self.assertEqual(code, 1)
        self.assertIn("conflicts: 1", buffer.getvalue())

    def test_strict_passes_clean_dataset(self):
        path = write_dataset([{"text": "rotate keys", "label": "ops"}])
        self.addCleanup(path.unlink)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main([str(path), "--min-count", "1", "--strict"])
        self.assertEqual(code, 0)
