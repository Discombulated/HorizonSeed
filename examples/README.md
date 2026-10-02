# Synthetic examples

All text here was written for this public derivative. The saved findings are
manually authored inputs for exercising the scorer, not engine predictions.
They contain zero API calls and establish no model quality result.

From the repository root, score the two invented examples offline:

```console
python tools/evaluate_llm_benchmark.py --gold examples/synthetic_gold.jsonl --predictions examples/synthetic_saved_findings.jsonl
```

The expected scorer counts are TP 1, FP 0, FN 0, TN 1. This is a schema and
arithmetic example, not a benchmark. The public tests also exercise the
finding-level scorer with invented text, both a matching and a missing finding.

For structural validation of the runner's input without a model call:

```console
python tools/run_horizonseed_llm_benchmark.py --cases examples/synthetic_cases.jsonl --dry-run --out reports/synthetic_dry_run.jsonl
```

Omitting `--dry-run` selects live provider use, sends the example text to the
configured provider, and may incur costs. Live execution has not been validated
as part of this release preparation.
