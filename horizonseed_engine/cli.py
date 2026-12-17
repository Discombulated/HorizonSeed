import argparse, json, sys
from .pipeline import analyse
from .report import write_report
from .feasibility import production_ceiling

def main(argv=None):
    ap = argparse.ArgumentParser(prog="horizonseed")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyse"); a.add_argument("files", nargs="+")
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
    s = sub.add_parser("serve", help="run the HTTP API/UI (config via HS_* env; see docs/PRODUCTION.md)")
    s.add_argument("--host", default=None, help="override HS_HOST")
    s.add_argument("--port", type=int, default=None, help="override HS_PORT")
    f = sub.add_parser("feasibility")
    f.add_argument("--target", type=float, required=True)
    f.add_argument("--yield", dest="y", type=float, default=1.0)
    f.add_argument("--capacity", action="append", default=[],
                   help="name=value, same units")
    args = ap.parse_args(argv)
    if args.cmd == "serve":
        import os
        if args.host is not None:
            os.environ["HS_HOST"] = args.host
        if args.port is not None:
            os.environ["HS_PORT"] = str(args.port)
        from .server import main as serve_main
        return serve_main()
    if args.cmd == "analyse":
        try:
            result = analyse(args.files)
        except (OSError, ValueError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 2
        write_report(result, args.html, args.json)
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
        write_report(result, args.html, args.json)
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
            caps = {k: float(v) for k, v in
                    (c.split("=", 1) for c in args.capacity)}
            result = production_ceiling(caps, args.y, args.target)
        except ValueError as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, indent=2))
    return 0
if __name__ == "__main__":
    sys.exit(main())
