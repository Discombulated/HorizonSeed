#!/usr/bin/env python3
"""Run HorizonSeed's live analysis pipeline on one PDF document.

The PDF is downloaded by the workflow, extracted page-by-page from PyMuPDF text
blocks with image-adjacent caption filtering and OCR fallback, then passed to Pass 1 and Pass 2. This is a
single-document demonstration, not a benchmark with precision/recall claims.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from collections import OrderedDict
from pathlib import Path
from types import SimpleNamespace

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Preformatted, SimpleDocTemplate, Spacer, Paragraph

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(TOOLS))
from run_diagnostics import export_run_diagnostics
from pdf_text_extraction import extract_pdf_text


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--document-id", default="NDS-2026-LIVE")
    ap.add_argument("--max-chars", type=int, default=20000)
    ap.add_argument("--max-insights", type=int, default=12)
    ap.add_argument("--target-chunks", type=int, default=2)
    ap.add_argument("--max-workers", type=int, default=1)
    ap.add_argument("--thorough", action="store_true")
    ap.add_argument(
        "--swarm", action="store_true",
        help="Enable independent detector agents, including the configured red-team model",
    )
    args = ap.parse_args()

    if not os.environ.get("NVIDIA_API_KEY", "").strip():
        raise SystemExit("NVIDIA_API_KEY is not present in the runner environment")
    if not args.pdf.is_file() or args.pdf.stat().st_size == 0:
        raise SystemExit("Input PDF is missing or empty")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    text_path = args.out_dir / "source-extracted.txt"
    extraction = extract_pdf_text(args.pdf, text_path)
    document_text = extraction["document_text"]
    pages = extraction["pdf_pages"]
    if len(document_text.strip()) < 500:
        raise SystemExit(
            "PDF text extraction plus OCR produced fewer than 500 non-whitespace "
            "characters; no live model run was started."
        )
    print(
        f"[input] OCR fallback pages: {extraction['ocr_pages'] or 'none'}",
        flush=True,
    )

    # Import the existing live benchmark harness only for its tested Streamlit
    # shim, serialization and prediction function. The source text is supplied
    # directly; no synthetic claim-pair corpus is involved.
    import run_horizonseed_llm_benchmark as harness

    run_id = f"pdf-{uuid.uuid4().hex}"
    state_store = harness.StateStore.benchmark(ROOT, run_id=run_id)
    os.environ["HORIZONSEED_BENCHMARK_RUN_ID"] = state_store.run_id
    harness._install_streamlit_mock()
    hz = harness._import_app(verbose=True)
    if hz.APP_STATE_STORE.root != state_store.root:
        raise RuntimeError("HorizonSeed imported with an unexpected state namespace")

    client = hz.get_client(os.environ["NVIDIA_API_KEY"])
    run_state = hz.ThreadSafeAPIState(OrderedDict(), 0, 0, hz.NVIDIA_RPM_LIMIT)
    counter = harness._CallCounter(hz)
    counter.install()

    started = time.time()
    print(f"[input] PDF bytes: {args.pdf.stat().st_size}", flush=True)
    print(f"[input] PDF pages: {pages if pages is not None else 'unknown'}", flush=True)
    print(f"[input] Extracted text characters: {len(document_text)}", flush=True)
    print("[preflight] Resolving judge model", flush=True)
    judge_model = hz.resolve_judge_model(client, run_state, None)

    trace = hz.create_discovery_trace(
        document_text, document_id=args.document_id,
    )
    run_args = SimpleNamespace(
        max_chars=args.max_chars,
        max_insights=args.max_insights,
        target_chunks=args.target_chunks,
        thorough=args.thorough,
        max_workers=args.max_workers,
        swarm=args.swarm,
    )
    row = {"case_id": args.document_id}
    try:
        record = harness.predict_one(
            hz, counter, client, run_state, row, run_args,
            document_text, state_store, progress=None, discovery_trace=trace,
        )
    except Exception as exc:
        record = {
            "case_id": args.document_id,
            "decision": "error",
            "n_findings": 0,
            "predicted_findings": [],
            "status": "failed",
            "error": f"{type(exc).__name__}: {exc}",
        }
        if trace is not None:
            trace.finish(status="failed", final_count=0,
                         reason=f"uncaught_exception:{type(exc).__name__}")

    record["diagnostic_artifacts"] = export_run_diagnostics(state_store, args.out_dir)
    record["run_metadata"] = {
        "input_file": args.pdf.name,
        "input_bytes": args.pdf.stat().st_size,
        "pdf_pages": pages,
        "extracted_text_characters": len(document_text),
        "ocr_pages": extraction["ocr_pages"],
        "page_character_counts": extraction["page_character_counts"],
        "caption_blocks_removed_by_page": extraction["caption_blocks_removed_by_page"],
        "page_furniture_removed_by_page": extraction["page_furniture_removed_by_page"],
        "removed_blocks_path": extraction["removed_blocks_path"],
        "removed_block_count": extraction["removed_block_count"],
        "raw_text_sha256": extraction["raw_text_sha256"],
        "cleaned_text_sha256": extraction["cleaned_text_sha256"],
        "started_unix": started,
        "elapsed_seconds": round(time.time() - started, 2),
        "judge_model_resolved": judge_model,
        "red_team_model": hz.RED_TEAM_MODEL if args.swarm else None,
        "red_team_temperature": hz.RED_TEAM_TEMPERATURE if args.swarm else None,
        "swarm_enabled": args.swarm,
        "api_calls_total": run_state.call_count_total,
        "model_usage": counter.snapshot(),
        "state_namespace": run_id,
        "pipeline": "Pass 1 extraction -> Pass 2 adversarial detection/classification/judge/gates",
        "input_method": "PyMuPDF page.get_text(blocks) extraction with photo-caption-only filtering, running header/footer removal, preserved PDF block order, auditable removed-block sidecar, and Tesseract OCR fallback for sparse/image-only pages; exact contiguous quote matching with case/terminal-punctuation normalization only",
    }
    raw = json.dumps(record, ensure_ascii=False, indent=2)
    json_path = args.out_dir / "horizonseed-raw-output.json"
    json_path.write_text(raw + "\n", encoding="utf-8")

    styles = getSampleStyleSheet()
    pdf_path = args.out_dir / "horizonseed-raw-output.pdf"
    doc = SimpleDocTemplate(
        str(pdf_path), pagesize=A4, rightMargin=15*mm, leftMargin=15*mm,
        topMargin=15*mm, bottomMargin=15*mm,
        title="HorizonSeed raw live output",
    )
    # Keep the PDF strictly to the serialized pipeline output: no executive
    # summary, interpretation, scores added by this wrapper, or editorial text.
    story = [Preformatted(raw, styles["Code"], maxLineLength=105)]
    doc.build(story)
    print(f"[result] status={record.get('status')} decision={record.get('decision')}", flush=True)
    print(f"[result] findings={record.get('n_findings', 0)}", flush=True)
    print(f"[result] API calls={run_state.call_count_total}", flush=True)
    print(f"[artifact] {json_path.name}", flush=True)
    print(f"[artifact] {pdf_path.name}", flush=True)
    # Preserve diagnostic artifacts, but never let a caught analysis exception
    # produce a green Actions run. A valid zero-finding analysis is still a
    # successful execution; analytical quality is evaluated separately.
    execution = record.get("execution") or {}
    failed_stages = [
        key for key in ("failed_pass1_chunks", "judge_failures", "pass2_failures",
                        "scenario_failures", "ledger_failures")
        if execution.get(key)
    ]
    if record.get("status") != "success" or failed_stages:
        print(
            f"[result] pipeline failure: status={record.get('status')}; failed_stages={failed_stages}",
            file=sys.stderr, flush=True,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
