"""Headless LLM benchmark runner for HorizonSeed.

Feeds raw document/excerpt text through HorizonSeed's REAL LLM pipeline
(Pass 1 extraction -> adversarial Pass 2 -> classifier -> judge -> gates)
with Streamlit mocked out, hiding gold labels, and writes per-case
predictions to `predictions.jsonl`.

SCOPE / LIMITATION (read before using the numbers)
==================================================
The benchmark data (cases.jsonl) ships abstracted claim pairs
(claim_a / claim_b) plus a source_locator — NOT the full source documents.
We therefore synthesize each case's "raw document" as the concatenation of
the two claim statements (the only excerpt we possess), then let the FULL
LLM pipeline independently extract entities and DISCOVER whether a
contradiction/delivery-risk/external-critique exists.  This measures the
LLM discovery layer (not the deterministic adapter/gate baseline, which is
`run_benchmark.py`).  Gold fields are never written to the prediction file;
the evaluator (`evaluate_llm_benchmark.py`) joins on case_id from the hidden
gold.  Real-policy full-document recall requires v2 data with real excerpts.

API COST
========
Requires an NVIDIA NIM API key.  Key is read from the NVIDIA_API_KEY
environment variable or `--api-key`.  The key is used only in-process and is
NEVER written to any output file.  Per-model call counts are recorded for the
evaluator's cost summary.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from collections import Counter, OrderedDict
from pathlib import Path
from typing import Any
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
BENCH = Path(os.environ.get("HORIZONSEED_BENCHMARK_ROOT", REPO / "private_inputs"))
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
from state_store import StateStore  # noqa: E402
from benchmark_deadline import CaseDeadlineController, ProgressCheckpoint, run_cases  # noqa: E402

# --------------------------------------------------------------------------- #
# Streamlit mock (the same proven pattern as hz_small_test.py / hz_p2dbg3.py)
# --------------------------------------------------------------------------- #
def _install_streamlit_mock() -> dict:
    """Install a no-op ``streamlit`` module so app.py imports headlessly.

    Returns the real dict used for ``st.session_state`` so callers can seed it.
    """
    st = mock.MagicMock()

    def _columns(spec=None, *a, **k):
        n = len(spec) if isinstance(spec, (list, tuple)) else 2
        return tuple(mock.MagicMock() for _ in range(n))

    st.columns.side_effect = _columns
    # Importing app.py must not simulate a user clicking its Run button.
    st.button.return_value = False
    st.expander.return_value.__enter__.return_value = mock.MagicMock()
    st.expander.return_value.__exit__.return_value = None
    st.empty.return_value = mock.MagicMock()
    st.progress.return_value = mock.MagicMock()
    st.stop = lambda: None
    st.set_page_config = lambda *a, **k: None
    state = {}
    st.session_state = state
    st.query_params = {}
    sys.modules["streamlit"] = st
    # Streamlit submodules the app may reference (e.g. type hints).
    from types import ModuleType
    for sub in ("runtime", "runtime.scriptrunner", "delta_generator"):
        m = ModuleType(f"streamlit.{sub}")
        m.DeltaGenerator = object
        m.scriptrunner = ModuleType(f"streamlit.{sub}.scriptrunner")
        sys.modules[f"streamlit.{sub}"] = m
    return state


def _import_app(verbose: bool = False):
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    import app  # noqa: PLC0415  (streamlit already mocked in sys.modules)
    if verbose:
        print(f"[import] loaded {app.__name__} from {REPO}", flush=True)
    return app


def load_cases(cases_jsonl: Path):
    with cases_jsonl.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)
def build_document(row: dict) -> str:
    """Synthesize the raw document from the case's two claim statements.

    This is the only excerpt text available for a case in v1.  The pipeline
    receives raw text only — never the gold/expected fields.
    """
    claim_a = str(row.get("claim_a", "")).strip()
    claim_b = str(row.get("claim_b", "")).strip()
    return f"{claim_a}\n{claim_b}"


def _snapshot_card(card) -> dict:
    """Serialize one surviving InsightCard into the prediction schema."""
    evidence = getattr(card, "_evidence_excerpt", "") or ""
    return {
        "title": card.title,
        "description": card.description,
        "why_dangerous": card.why_dangerous,
        "finding_class": getattr(card, "finding_class", "contradiction"),
        "claim_relation": getattr(card, "claim_relation", "unknown"),
        "signal_type": card.signal_type,
        "confidence": card.confidence,
        "confidence_score": getattr(card, "_confidence_score", 0.0),
        "judge_score": getattr(card, "_judge_score", 0.0) or 0.0,
        "mechanism": getattr(card, "_contradiction_strength", ""),
        "anchor_support": getattr(card, "_anchor_support", ""),
        "contradiction_type": getattr(card, "_contradiction_type", ""),
        "agent_id": getattr(card, "agent_id", ""),
        # ---- V4.1 provenance / dual-gate trace (2026-09-11) ----
        "candidate_origin": getattr(card, "candidate_origin", ""),
        "_v2_gate_result": getattr(card, "_v2_gate_result", ""),
        "_v4_gate_result": getattr(card, "_v4_gate_result", ""),
        "proposal_ids": list(getattr(card, "proposal_ids", []) or []),
        "proposal_features": dict(getattr(card, "proposal_features", {}) or {}),
        "evidence_excerpt": evidence,
        "source_quote_a": getattr(card, "source_quote_a", ""),
        "source_quote_b": getattr(card, "source_quote_b", ""),
        "scenario_status": getattr(card, "_scenario_status", "not_generated"),
    }


class _CallCounter:
    def __init__(self, hz):
        self.hz = hz
        self.per_model = {}
        self._orig = hz.make_api_call

    def install(self):
        self.per_model = {}
        self.hz.make_api_call = self._counting

    def _counting(self, client, model_name, prompt, temperature, max_tokens,
                  state, *args, **kwargs):
        self.per_model[model_name] = self.per_model.get(model_name, 0) + 1
        return self._orig(client, model_name, prompt, temperature, max_tokens,
                          state, *args, **kwargs)

    def snapshot(self):
        return dict(self.per_model)


def predict_one(hz, counter, client, run_state, row, args, doc_text,
                state_store: StateStore, progress: ProgressCheckpoint | None = None,
                discovery_trace=None) -> dict:
    """Run one benchmark case through Pass1 -> Pass2 -> judge."""
    t0 = time.time()
    all_res = []
    pass1_errors = []
    pass1_total_chunks = 0
    if progress is not None:
        progress.started("pass1")

    # ---- Pass 1: LLM extraction -------------------------------------------
    for completed, c_idx, total, msg, parsed in hz.run_pass1(
        doc_text, client, hz.DEFAULT_EXTRACTION_MODEL, None, run_state,
        max_chars=args.max_chars, whole_doc_model=None, pass1_workers=1,
        discovery_trace=discovery_trace,
    ):
        pass1_total_chunks = max(pass1_total_chunks, int(total or 0))
        if msg:
            pass1_errors.append({"chunk": c_idx, "error": str(msg)})
        if parsed:
            all_res.append(parsed)

    if progress is not None:
        progress.completed("pass1", chunks=len(all_res), failed_chunks=len(pass1_errors))

    if not all_res:
        # No usable extraction is an execution failure, not a semantic reject.
        if progress is not None:
            progress.started("final")
            progress.completed("final", n_findings=0, status="failed")
        if discovery_trace is not None:
            discovery_trace.finish(status="failed", final_count=0, reason="no_usable_pass1_results")
        return {
            "case_id": row["case_id"],
            "decision": "error",
            "n_findings": 0,
            "finding_class": "none",
            "predicted_findings": [],
            "discovered_claim_pairs": [],
            "evidence_quotes": [],
            "trace": {"n_structural": 0, "n_raw": 0, "n_after_early_dedup": 0,
                       "n_after_prefilter": 0, "n_grounded": 0, "n_verified": 0,
                       "n_internal": 0, "n_judged": 0, "n_after_final_gates": 0,
                       "n_after_dedup": 0, "n_final": 0},
            "status": "failed",
            "execution": {"stage": "pass1", "total_chunks": pass1_total_chunks,
                          "successful_chunks": 0, "failed_chunks": pass1_errors},
            "error": "Pass 1 produced no usable extraction results",
            "prompt_chars": len(doc_text),
            "api_calls": run_state.call_count_total,
            "model_usage": counter.snapshot(),
            "elapsed_s": round(time.time() - t0, 2),
        }

    elements = hz.merge_extractions(all_res)

    # ---- Pass 2: adversarial detection + classifier + judge + gates --------
    if progress is not None:
        progress.started("pass2")
    trace = {}
    insights = hz.run_pass2_adversarial(
        doc_text, elements, client, None, run_state,
        max_chars=args.max_chars,
        max_insights=args.max_insights,
        target_chunks=args.target_chunks,
        thorough=args.thorough,
        max_workers=args.max_workers,
        swarm_enabled=args.swarm,
        memory_path=None,  # do NOT pollute persistent cross-doc memory
        doc_id=f"bench_{row['case_id']}",
        trace=trace,
        state_store=state_store,
        discovery_trace=discovery_trace,
    )
    if progress is not None:
        progress.completed("pass2")

    findings = [_snapshot_card(c) for c in insights]
    had_finding = bool(findings)
    decision = "keep" if had_finding else "reject"

    # Top finding's class decides the prediction's finding_class label.
    if had_finding:
        best = max(findings, key=lambda f: f["confidence_score"])
        finding_class = best["finding_class"]
    else:
        finding_class = "none"

    discovered = [
        {"claim_a": f["title"], "claim_b": f["description"]} for f in findings
    ]
    quotes = list(dict.fromkeys(
        f["evidence_excerpt"] for f in findings if f["evidence_excerpt"]
    ))

    if progress is not None:
        progress.started("final")
        progress.completed("final", n_findings=len(findings))
    if discovery_trace is not None:
        discovery_trace.finish(status="completed", final_count=len(findings))

    return {
        "case_id": row["case_id"],
        "decision": decision,
        "n_findings": len(findings),
        "finding_class": finding_class,
        "predicted_findings": findings,
        "discovered_claim_pairs": discovered,
        "evidence_quotes": quotes,
        "trace": trace,
        "status": ("partial" if pass1_errors or getattr(run_state, "judge_failures", [])
                   or getattr(run_state, "pass2_failures", [])
                   or getattr(run_state, "scenario_failures", [])
                   or getattr(run_state, "ledger_failures", []) else "success"),
        "execution": {
            "stage": "complete",
            "total_pass1_chunks": pass1_total_chunks,
            "successful_pass1_chunks": len(all_res),
            "failed_pass1_chunks": pass1_errors,
            "judge_failures": getattr(run_state, "judge_failures", []),
            "pass2_failures": getattr(run_state, "pass2_failures", []),
            "scenario_failures": getattr(run_state, "scenario_failures", []),
            "ledger_failures": getattr(run_state, "ledger_failures", []),
        },
        "prompt_chars": len(doc_text),
        "extracted_numbers": len(elements.get("numbers", [])),
        "extracted_instruments": len(elements.get("policy_instruments", [])),
        "api_calls": run_state.call_count_total,
        "model_usage": counter.snapshot(),
        "elapsed_s": round(time.time() - t0, 2),
    }


def dryrun_record(hz, row, args) -> dict:
    """Structural validation with no API key / no network access."""
    doc_text = build_document(row)
    required = ["run_pass1", "merge_extractions", "run_pass2_adversarial",
                "ThreadSafeAPIState", "DEFAULT_EXTRACTION_MODEL",
                "NVIDIA_RPM_LIMIT", "get_client", "resolve_judge_model"]
    missing = [name for name in required if not hasattr(hz, name)]
    return {
        "case_id": row["case_id"],
        "decision": "dry_run",
        "n_findings": 0,
        "finding_class": "dry_run",
        "predicted_findings": [],
        "discovered_claim_pairs": [],
        "evidence_quotes": [],
        "dry_run": True,
        "status": "ok" if not missing else f"missing:{','.join(missing)}",
        "prompt_chars": len(doc_text),
        "doc_chars": len(doc_text),
        "api_calls": 0,
        "model_usage": {},
        "elapsed_s": 0.0,
    }


def _resolve_key(args) -> str:
    key = args.api_key or os.environ.get("NVIDIA_API_KEY", "") or ""
    key = key.strip()
    if not key:
        raise SystemExit(
            "No NVIDIA_API_KEY found. Supply --api-key or set the "
            "NVIDIA_API_KEY environment variable (dry-run needs none)."
        )
    return key


def _append_predictions(path: Path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _run_worker(args) -> int:
    """Execute one case in a child process selected by the controller."""
    # The controller writes this request as UTF-8. Decoding sys.stdin with the
    # platform's preferred encoding (cp1252 on Windows) corrupts non-ASCII
    # characters and can yield lone surrogates, so read the bytes directly and
    # decode them as UTF-8 regardless of the ambient locale.
    request = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    row = request["payload"]
    case_id = str(request["case_id"])
    progress = ProgressCheckpoint(args.progress_file, case_id)
    progress.started("preflight")
    state_store = StateStore.from_environment(REPO)
    state_store.ensure_root()
    _install_streamlit_mock()
    hz = _import_app(args.verbose)
    if hz.APP_STATE_STORE.root != state_store.root:
        raise RuntimeError("benchmark worker imported with the wrong StateStore")
    discovery_trace = hz.create_discovery_trace(
        build_document(row), document_id=f"bench_{case_id}",
    )
    client = hz.get_client(_resolve_key(args))
    run_state = hz.ThreadSafeAPIState(OrderedDict(), 0, 0, hz.NVIDIA_RPM_LIMIT)
    counter = _CallCounter(hz)
    counter.install()
    hz.resolve_judge_model(client, run_state, None)
    progress.completed("preflight")
    try:
        result = predict_one(
            hz, counter, client, run_state, row, args,
            build_document(row), state_store, progress, discovery_trace,
        )
    except Exception as exc:  # noqa: BLE001
        result = {
            "case_id": case_id,
            "decision": "error",
            "n_findings": 0,
            "finding_class": "none",
            "predicted_findings": [],
            "discovered_claim_pairs": [],
            "evidence_quotes": [],
            "status": "failed",
            "error": f"{type(exc).__name__}: {exc}",
            "api_calls": run_state.call_count_total,
            "model_usage": counter.snapshot(),
        }
        if discovery_trace is not None:
            discovery_trace.finish(status="failed", final_count=0, reason=f"worker_exception:{type(exc).__name__}")
    Path(args.worker_result).write_text(
        json.dumps(result, ensure_ascii=False), encoding="utf-8"
    )
    return 0


def _run_live_parent(args, rows, state_store) -> int:
    """Schedule live cases through the process deadline controller."""
    controller = CaseDeadlineController(
        state_store,
        [sys.executable, str(Path(__file__).resolve()), "--worker"],
        worker_env={"NVIDIA_API_KEY": _resolve_key(args)},
    )
    for flag, value in (
        ("--max-chars", args.max_chars),
        ("--max-insights", args.max_insights),
        ("--target-chunks", args.target_chunks),
        ("--max-workers", args.max_workers),
    ):
        controller.worker_command.extend([flag, str(value)])
    if args.thorough:
        controller.worker_command.append("--thorough")
    if args.swarm:
        controller.worker_command.append("--swarm")
    if args.verbose:
        controller.worker_command.append("--verbose")

    def on_result(rec: dict[str, Any]) -> None:
        _append_predictions(args.out, [rec])
        status = rec.get("status")
        if status == "timeout":
            print(f"  [timeout] {rec['case_id']}: {rec['elapsed_s']:.1f}s", flush=True)
        elif status == "failed":
            print(f"  [failed] {rec['case_id']}: {rec.get('error', '')}", flush=True)
        elif status == "partial":
            print(f"  [partial] {rec['case_id']}: {rec.get('decision')} "
                  f"({rec.get('n_findings', 0)} findings; execution incomplete)", flush=True)
        else:
            print(f"  [run] {rec['case_id']}: {rec.get('decision')} "
                  f"({rec.get('n_findings', 0)} findings)", flush=True)

    results = run_cases(controller, rows, args.case_deadline, on_result)
    total_calls = sum(int(rec.get("api_calls", 0) or 0) for rec in results)
    usage = Counter()
    for rec in results:
        usage.update(rec.get("model_usage", {}))
    print(f"\nTotal API calls across run: {total_calls}")
    print("Model usage:", dict(usage))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cases", type=Path, default=BENCH / "benchmark" / "cases.jsonl")
    ap.add_argument(
        "--out", type=Path,
        default=Path(__file__).resolve().parent / "predictions_llm.jsonl",
    )
    ap.add_argument(
        "--dry-run", action="store_true",
        help="Structural validation only; no API key, no network.",
    )
    ap.add_argument(
        "--api-key", default=None,
        help="NVIDIA NIM API key (prefer NVIDIA_API_KEY env var).",
    )
    ap.add_argument("--limit", type=int, default=None,
                    help="Only run the first N cases (for a smoke test).")
    ap.add_argument("--ids", default=None,
                    help="Comma-separated case_ids to run, e.g. SYN-001,SYN-002.")
    ap.add_argument("--max-chars", type=int, default=20000)
    ap.add_argument("--max-insights", type=int, default=12)
    ap.add_argument("--target-chunks", type=int, default=1)
    ap.add_argument("--thorough", action="store_true")
    ap.add_argument("--max-workers", type=int, default=1)
    ap.add_argument(
        "--swarm", action="store_true",
        help="Enable the 3-detector swarm (default: single critical-analyst).",
    )
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--case-deadline", type=float, default=1800.0,
                    help="Hard wall-clock deadline for each live case in seconds.")
    ap.add_argument("--worker", action="store_true",
                    help=argparse.SUPPRESS)
    ap.add_argument("--worker-result", type=Path, default=None,
                    help=argparse.SUPPRESS)
    ap.add_argument("--progress-file", type=Path, default=None,
                    help=argparse.SUPPRESS)
    ap.add_argument("--no-verbose", action="store_true",
                    help=argparse.SUPPRESS)
    args = ap.parse_args()

    # Worker mode must use the store run id selected by the parent.
    if args.worker:
        if args.worker_result is None or args.progress_file is None:
            raise SystemExit("worker mode requires --worker-result and --progress-file")
        return _run_worker(args)

    # This must happen before importing app: app.py binds its persistence
    # namespace at module import time.  A fresh id isolates concurrent runs.
    state_store = StateStore.benchmark(REPO, run_id=f"llm-{uuid.uuid4().hex}")
    os.environ["HORIZONSEED_BENCHMARK_RUN_ID"] = state_store.run_id

    rows = list(load_cases(args.cases))
    if args.ids:
        wanted = {x.strip() for x in args.ids.split(",") if x.strip()}
        rows = [r for r in rows if r["case_id"] in wanted]
    if args.limit is not None:
        rows = rows[: args.limit]
    print(f"Loaded {len(rows)} cases from {args.cases}")

    mode = "dry_run" if args.dry_run else "live"
    print(f"Mode: {mode}")
    print(f"State namespace: {state_store.root}")

    if mode == "dry_run":
        _install_streamlit_mock()
        hz = _import_app(args.verbose)
        if hz.APP_STATE_STORE.root != state_store.root:
            raise RuntimeError("benchmark app imported with the wrong StateStore")
        out_records = [dryrun_record(hz, row, args) for row in rows]
        _append_predictions(args.out, out_records)
        for rec in out_records:
            print(f"  [dry] {rec['case_id']}: {rec['status']} "
                  f"(doc={rec['doc_chars']} chars)")
        print(f"Wrote {len(out_records)} dry-run records to {args.out}")
        return

    return _run_live_parent(args, rows, state_store)


if __name__ == "__main__":
    main()
