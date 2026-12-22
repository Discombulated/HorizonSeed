"""HTML report. Limitations first; candidates, not findings.

Two extraction shapes: the offline demo (selected_sentences, by construction)
and saved pilot records (M0/G3/G4/G5 + unsupported breakdown, limitations
carrying the rev1 G3 gate failure). The records section never hides a G3 fail.
"""
import html, json

def _page(x):
    if x.get("page") is None:
        return "page unknown (no page markers in source text)"
    return f"p.{x['page']}"

def render_html(result, title=None):
    e = result["extraction"]
    if title is None:
        title = ("HorizonSeed — pilot-records extraction, heuristic pairing"
                 if "M0" in e else
                 "HorizonSeed demo — offline extractor, heuristic pairing")
    rows = []
    for i, f in enumerate(result["candidate_pairs"], 1):
        ev = "".join(
            f"<blockquote>{html.escape(x['quote'])}"
            f"<footer>{html.escape(x['doc_id'])} · {_page(x)} · "
            f"[{x['start']},{x['end']}) · {html.escape(x['kind'])}</footer></blockquote>"
            for x in f["evidence"])
        chain = "".join(
            f"<li><b>{html.escape(s['basis'])}:</b> {html.escape(s['link'])}</li>"
            for s in f["pathway"]["chain"])
        rows.append(
            f"<section class='finding {html.escape(f['label'])}'><h3>Candidate #{i} "
            f"{html.escape(', '.join(f['types']))} "
            f"<span class='label'>{html.escape(f['label'])}</span></h3>{ev}"
            f"<p>{html.escape(' '.join(f['reasons']))}</p>"
            f"<p><b>Conditional pathway (evidence-labelled, not a prediction):</b></p>"
            f"<ol>{chain}</ol>"
            f"<p>{html.escape(f['pathway']['note'])}</p>"
            + "".join(
                f"<p><b>Precedent ({html.escape(pr['provenance'])}):</b> "
                f"{html.escape(pr['title'])} — {html.escape(pr['lesson'])} "
                f"<i>{html.escape(pr['use'])}.</i></p>"
                for pr in f.get("precedents", []))
            + f"<p><b>Missing evidence:</b> "
            f"{html.escape('; '.join(f['missing_evidence']) or 'none')}</p></section>")
    docs = "".join(
        f"<li>{html.escape(d['title'])} — {d['chars']} chars, "
        f"sha256 {d['sha256'][:16]}…, pages: "
        f"{d['pages'] if d['pages'] is not None else 'unknown (no page markers)'}"
        f"</li>" for d in result["documents"])
    rejected = []
    for f in result.get("rejected_candidates", []):
        evidence = "".join(
            f"<blockquote>{html.escape(x['quote'])}<footer>"
            f"{html.escape(x['doc_id'])} · {_page(x)} · [{x['start']},{x['end']})"
            f"</footer></blockquote>" for x in f["evidence"])
        reasons = "".join(f"<li>{html.escape(reason)}</li>" for reason in f["reasons"])
        rejected.append(f"<li><b>Unsupported</b>{evidence}<ul>{reasons}</ul></li>")
    limitations = "".join(f"<li>{html.escape(x)}</li>" for x in result["limitations"])
    if "M0" in e:  # pilot-records extraction
        def _pct(r):
            return "n/a" if r["rate_percent"] is None else f"{r['rate_percent']:.2f}%"
        def _gate(r, label):
            if r.get("pass") is None:
                return ""
            return f" — {'PASS' if r['pass'] else 'FAIL'} ({label})"
        breakdown = "".join(
            f"<li>{html.escape(cat)}: {v['count']}"
            + (f" ({v['share_of_unsupported']:.1%} of unsupported)"
               if v["share_of_unsupported"] is not None else "") + "</li>"
            for cat, v in e["unsupported_breakdown"].items())
        unsupported_rows = "".join(
            f"<li><b>{html.escape(u['category'])}</b> (chunk {u['chunk_id']}): "
            f"<q>{html.escape(u['quote'])}</q><br>{html.escape(u['rationale'])} "
            f"Token overlap vs best source sentence: containment "
            f"{u['containment']:.2f}, jaccard {u['jaccard']:.2f}, longest "
            f"verbatim run {u['longest_verbatim_token_run']} token(s).<br>"
            f"Best source sentence: <q>{html.escape(u['best_source_sentence'])}</q></li>"
            for u in result.get("unsupported_quotes", []))
        extraction_html = f"""<h2>Extraction from saved pilot records (offline re-validation)</h2>
<p>{html.escape(e['method'])}. Records: {html.escape(e['records_file'])} ·
calls attempted {e['calls_attempted']} · valid calls {e['valid_calls']} ·
raw occurrences {e['raw_occurrences']} · valid {e['valid_occurrences']} ·
claims structured (de-duplicated) {len(result['claims'])}.</p>
<ul>
<li>M0 (valid / raw): {_pct(e['M0'])} ({e['M0']['numerator']}/{e['M0']['denominator']})</li>
<li>G3 unsupported: {_pct(e['G3_unsupported'])} ({e['G3_unsupported']['numerator']}/{e['G3_unsupported']['denominator']}){_gate(e['G3_unsupported'], 'threshold &le;5%')}</li>
<li>G4 union (ambiguous/over-length/non-contiguous): {_pct(e['G4_union'])}{_gate(e['G4_union'], 'threshold &le;10%')}</li>
<li>G5 call validity: {_pct(e['G5_call_validity'])} ({e['G5_call_validity']['numerator']}/{e['G5_call_validity']['denominator']}){_gate(e['G5_call_validity'], 'threshold &ge;95%')}</li>
</ul>
<p>{html.escape(e['note'])}</p>
<h3>Unsupported breakdown (G3 triage categories)</h3><ul>{breakdown}</ul>
<h3>Unsupported quotes with evidence</h3>
<ul>{unsupported_rows or '<li>None in this records file.</li>'}</ul>"""
        summary_line = f"Chunks: {result['chunks']} · Claims structured: {len(result['claims'])}."
    else:  # offline demo, by construction
        extraction_html = ""
        summary_line = (f"Chunks: {result['chunks']} · Sentences selected offline: "
                        f"{e['selected_sentences']} · Claims structured: "
                        f"{len(result['claims'])}. {html.escape(e['note'])}")
    return f"""<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8">
<title>{html.escape(title)}</title><style>
body{{font-family:system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;line-height:1.5}}
blockquote{{border-left:4px solid #888;margin:.5rem 0;padding:.3rem 1rem;background:#f6f6f6}}
footer{{font-size:.85em;color:#555}} .label{{background:#dde;padding:.1rem .5rem;border-radius:1rem}}
.demonstrated .label{{background:#f8d7da}} .finding{{border:1px solid #ccc;border-radius:8px;padding:1rem;margin:1rem 0}}
.banner{{border:2px solid #b00;background:#fff4f4;border-radius:8px;padding:1rem}}
</style></head><body><h1>{html.escape(title)}</h1>
<div class="banner"><h2>Read this first — Limitations</h2><ul>{limitations}</ul></div>
<h2>Documents</h2><ul>{docs}</ul>
<p>{summary_line}</p>
{extraction_html}
<h2>Candidate pairs for analyst review (not findings)</h2>
{''.join(rows) or '<p>No candidate pairs passed the current checks. That is not evidence of consistency.</p>'}
<h2>Rejected candidate pairs</h2>
<ul>{''.join(rejected) or '<li>None recorded.</li>'}</ul>
</body></html>"""

def write_report(result, html_path, json_path=None):
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(render_html(result))
    if json_path:
        with open(json_path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(result, indent=2))
