# label-balance-audit

Audit a JSONL classification dataset before training: it reports labels that
fall below a minimum count and texts that carry more than one label.

Run it on a dataset:

python -m labelaudit.cli train.jsonl --min-count 20

Add `--json` for a machine-readable report, and `--max-conflicts` to control
how many duplicate texts are printed.

Tests:

python -m unittest discover -s tests
