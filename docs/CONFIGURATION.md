# Portable configuration

Application credentials already use `NVIDIA_API_KEY` or local Streamlit session
input. Engine state remains bound to the selected `StateStore`; no persistence
semantics were changed. The existing `HORIZONSEED_BENCHMARK_RUN_ID` chooses an
isolated benchmark namespace before app import. Discovery tracing is opt-in via
`HORIZONSEED_BENCHMARK_DISCOVERY_TRACE=1`; the case ID and optional trace output
path have corresponding `HORIZONSEED_BENCHMARK_CASE_ID` and
`HORIZONSEED_BENCHMARK_DISCOVERY_TRACE_PATH` variables.

Publication preparation replaces fixed machine paths in selected tools:

| Setting | Consumer | Unset default |
| --- | --- | --- |
| `HORIZONSEED_BENCHMARK_ROOT` | LLM runner and case-level evaluator | `private_inputs/` under this repository |
| `HORIZONSEED_TARGETED_GOLD` | Deterministic targeted runner | `private_inputs/gold/cases_gold.jsonl` |
| `HORIZONSEED_STAGE_GOLD` | Finding-level scorer | `private_inputs/gold_corpus.jsonl` |
| `HORIZONSEED_STAGE_PREDICTIONS` | Finding-level scorer | `private_inputs/predictions.jsonl` |
| `HORIZONSEED_STAGE_DOCS` | Finding-level scorer | `private_inputs/documents/` |
| `HORIZONSEED_STAGE_OUT` | Finding-level scorer | `reports/stage_scores.json` |

The benchmark-root consumer appends `benchmark/cases.jsonl`; its explicit
`--cases` or `--gold` argument takes precedence. The targeted runner accepts
`--gold`. Archive replay accepts `--archive`. Missing external inputs cause a
file error rather than silently substituting a different corpus. These private
inputs are intentionally absent from the candidate.

The finding-level scorer expects one `{case_id}.pipeline_doc.txt` per gold case,
and its output contains evidence excerpts. Keep real outputs private even when
the output path is configured outside the repository. The source-registry
guidance describes how to identify externally supplied data without republishing it.
