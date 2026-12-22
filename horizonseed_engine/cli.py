import argparse, json, sys
from .pipeline import analyse
from .report import write_report
from .feasibility import production_ceiling

def main(argv=None):
    ap = argparse.ArgumentParser(prog="horizonseed")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyse", help="legacy heuristic sentence and pairing demo")
    a.add_argument("files", nargs="+")
    a.add_argument("--html", default="horizonseed-report.html")
    a.add_argument("--json", default="horizonseed-report.json")
    r = sub.add_parser("analyse-records",
        help="analyse saved pilot-records.jsonl against its source, offline "
             "(no model call; rev1 G3 failed at 6.06%% > 5%%)")
    r.add_argument("--records", required=True, help="pilot-records.jsonl path")
    r.add_argument("--source", required=True, help="source document path")
    r.add_argument("--chunks", default=None,
                   help="optional approved chunk-list JSON (verified vs source)")
    r.add_argument("--html", default="horizonseed-records-report.html")
    r.add_argument("--json", default="horizonseed-records-report.json")
    ai = sub.add_parser("analyse-integrated",
        help="experimental integrated discovery on text or PDF files, offline "
             "(candidate-only; not real-document validated)")
    ai.add_argument("files", nargs="+")
    ai.add_argument("--json", default="horizonseed-integrated.json")
    ai.add_argument("--run-record", help="write a record binding the exact output bytes")
    ai.add_argument("--protocol", help="optional protocol file to fingerprint with the run record")
    nr = sub.add_parser("numeric-review", help="compare annotated original text locally")
    nr.add_argument("manifest", help="numeric-review/1 JSON manifest")
    ns = sub.add_parser("numeric-score", help="score against separately supplied adjudications")
    ns.add_argument("result", help="numeric-review JSON output")
    ns.add_argument("labels", help="numeric-adjudication/1 JSON labels")
    s = sub.add_parser("serve", help="run the HTTP API/UI (config via HS_* env; see docs/PRODUCTION.md)")
    s.add_argument("--host", default=None, help="override HS_HOST")
    s.add_argument("--port", type=int, default=None, help="override HS_PORT")
    f = sub.add_parser("feasibility")
    f.add_argument("--target", type=float, required=True)
    f.add_argument("--yield", dest="y", type=float, default=None,
                   help="yield fraction in [0,1]; required for a "
                        "feasibility judgement (never defaulted)")
    f.add_argument("--capacity", action="append", default=[],
                   help="name=value, same units")
    args = ap.parse_args(argv)
    if args.cmd == "numeric-score":
        from .numeric_adjudication import score_files
        try:
            result = score_files(args.result, args.labels)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, indent=2))
        return 0
    if args.cmd == "numeric-review":
        from .numeric_review import review_file
        try:
            result = review_file(args.manifest)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, indent=2))
        return 0
    if args.cmd == "serve":
        import os
        if args.host is not None:
            os.environ["HS_HOST"] = args.host
        if args.port is not None:
            os.environ["HS_PORT"] = str(args.port)
        from .server import main as serve_main
        return serve_main()
    if args.cmd == "analyse-integrated":
        from pathlib import Path
        from .integrated_pipeline import run_integrated
        from .ingestion import ingest
        try:
            if args.protocol and not args.run_record:
                raise ValueError("--protocol requires --run-record")
            destinations = [Path(args.json).resolve()]
            if args.run_record:
                destinations.append(Path(args.run_record).resolve())
            inputs = {Path(f).resolve() for f in args.files}
            if args.protocol:
                inputs.add(Path(args.protocol).resolve())
            if len(set(destinations)) != len(destinations) or any(p in inputs for p in destinations):
                raise ValueError("output paths must differ from inputs and each other")
            docs = [ingest(f, include_geometry=True) for f in args.files]
            result = run_integrated(docs)
            output = json.dumps(result, indent=2).encode("utf-8")
            protocol = Path(args.protocol).read_bytes() if args.protocol else None
            if args.run_record:
                from .intelligence_run_record import make_record
                import os
                try:
                    artifact = os.path.relpath(Path(args.json).resolve(), Path(args.run_record).resolve().parent)
                except ValueError:
                    artifact = str(Path(args.json).resolve())
                record = make_record(docs, output, protocol, artifact_path=artifact,
                    parameters={"entrypoint": "analyse-integrated", "l_max": 500,
                                "input_order": [d.doc_id for d in docs], "output_format": "json_indent_2_utf8",
                                "pdf_word_geometry": True, "protocol_supplied": bool(args.protocol), "model_calls": 0})
            Path(args.json).write_bytes(output)
            if args.run_record:
                Path(args.run_record).write_text(json.dumps(record, indent=2), encoding="utf-8")
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 2
        print(json.dumps({"pipeline": result["pipeline"],
          "limitations": result["limitations"],
          "counts": result["counts"], "json": args.json}, indent=2))
    elif args.cmd == "analyse":
        try:
            result = analyse(args.files)
        except (OSError, ValueError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 2
        try:
            write_report(result, args.html, args.json)
        except OSError as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 2
        print(json.dumps({"demo_label": result["demo_label"],
          "documents": len(result["documents"]),
          "claims": len(result["claims"]),
          "candidate_pairs": len(result["candidate_pairs"]),
          "extraction": result["extraction"], "html": args.html}, indent=2))
    elif args.cmd == "analyse-records":
        from .records import analyse_from_records
        try:
            result = analyse_from_records(args.records, args.source,
                                          chunks_path=args.chunks)
        except (OSError, ValueError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 2
        try:
            write_report(result, args.html, args.json)
        except OSError as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 2
        e = result["extraction"]
        print(json.dumps({"demo_label": result["demo_label"],
          "limitations": result["limitations"],
          "documents": len(result["documents"]),
          "claims": len(result["claims"]),
          "candidate_pairs": len(result["candidate_pairs"]),
          "M0": e["M0"], "G3_unsupported": e["G3_unsupported"],
          "G4_union": e["G4_union"], "G5_call_validity": e["G5_call_validity"],
          "unsupported_breakdown": e["unsupported_breakdown"],
          "provenance_missing": e["provenance"]["provenance_missing"],
          "html": args.html, "json": args.json}, indent=2))
    else:
        try:
            caps = {}
            for c in args.capacity:
                k, sep, v = c.partition("=")
                if not sep or not k.strip():
                    raise ValueError(
                        f"capacity must be name=value with a non-empty "
                        f"name, got {c!r}")
                if k in caps:
                    raise ValueError(
                        f"duplicate capacity {k!r}: refusing to silently "
                        f"overwrite {caps[k]} with {v!r}")
                caps[k] = float(v)
            result = production_ceiling(caps, args.y, args.target)
        except ValueError as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, indent=2))
    return 0
if __name__ == "__main__":
    sys.exit(main())
