import hashlib
import json

import pytest

from horizonseed_engine.ingestion import document_from_text, ingest_pdf
from horizonseed_engine.integrated_pipeline import run_integrated
from horizonseed_engine.table_discovery import discover_tables


def table(rows):
    return ("Institution: Library\nDefinition: Cost measure\n"
            "Denominator: visits\nBasis: nominal USD\n"
            + f"{'':24}{'FY 2021':>14}{'FY 2021':>14}\n"
            + f"{'Indicator':24}{'Estimate':>14}{'Actual':>14}\n"
            + "\n".join(f"{label:24}{a:>14}{b:>14}" for label, a, b in rows) + "\n")


def test_missing_semantic_context_abstains_instead_of_emitting_variance():
    text = (f"{'':24}{'FY 2021':>14}{'FY 2021':>14}\\n"
            f"{'Indicator':24}{'Estimate':>14}{'Actual':>14}\\n"
            f"{'Cost per visit':24}{'$44.22':>14}{'$25.43':>14}\\n")
    result = discover_tables(document_from_text("library", text))
    assert not result["comparisons"]
    assert not result["evaluated_pairs"]
    assert result["abstentions"]
    reason = result["abstentions"][0]["reason"]
    for field in ("institution", "definition", "denominator", "basis"):
        assert "missing_" + field in reason


def test_automatic_comparison_is_in_graph_and_traceable():
    doc = document_from_text("library", table([("Cost per visit", "$44.22", "$25.43")]))
    result = run_integrated([doc])
    pair, = result["table_discovery"]["comparisons"]
    assert pair["difference"] == "-1879/100"
    assert pair["compatibility"] == "INDETERMINATE"
    assert any(e["kind"] == "compares_with" for e in result["graph"]["edges"])
    assert result["intelligence_findings"][-1]["status"] == "CANDIDATE"
    for obs in result["table_discovery"]["observations"]:
        ev = obs["value_evidence"]
        assert doc.text[ev["start"]:ev["end"]] == ev["quote"]
    assert result["documents"][0]["source_sha256"] == hashlib.sha256(doc.text.encode()).hexdigest()


def test_footnotes_unknown_units_and_missing_values_abstain():
    doc = document_from_text("x", table([("Satisfaction1", "85%", "80%"),
                                         ("Visits", "100", "120"), ("Other", "NA", "10%")]))
    result = discover_tables(doc)
    assert not result["comparisons"]
    assert {x["reason"] for x in result["abstentions"]} == {"footnote review required", "unit not explicit"}


def test_parenthesized_percent_and_same_year_only():
    doc = document_from_text("x", table([("Change", "(2.4%)", "1.2%")]))
    pair, = discover_tables(doc)["comparisons"]
    assert pair["difference"] == "18/5"
    changed = doc.text.replace("FY 2021", "FY 2022", 1)
    assert not discover_tables(document_from_text("x", changed))["comparisons"]


def test_wrapped_label_and_value_offsets():
    text = table([]).rstrip() + '\nPercent change in "registered users as percent of\npopulation"  ' \
        + f"{'(2.4%)':>14}{'1.2%':>14}\n"
    doc = document_from_text("x", text)
    result = discover_tables(doc)
    pair, = result["comparisons"]
    assert pair["metric"] == 'Percent change in "registered users as percent of population"'
    for obs in result["observations"]:
        ev = obs["value_evidence"]
        assert doc.text[ev["start"]:ev["end"]] == ev["quote"]


def test_pdf_identity_is_bound_to_extracted_document(tmp_path, monkeypatch):
    path = tmp_path / "sample.pdf"
    path.write_bytes(b"original")
    monkeypatch.setattr("horizonseed_engine.ingestion._run_pdftotext", lambda *a, **kw: "Page one\f")
    doc = ingest_pdf(path)
    assert doc.source_sha256 == hashlib.sha256(b"original").hexdigest()
    assert doc.extraction_method == "pdftotext_layout"

    def changed(*args, **kwargs):
        path.write_bytes(b"changed")
        return "Page one\f"

    monkeypatch.setattr("horizonseed_engine.ingestion._run_pdftotext", changed)
    with pytest.raises(ValueError, match="changed during extraction"):
        ingest_pdf(path)


def test_integrated_cli_uses_ingestion(tmp_path, monkeypatch):
    from horizonseed_engine.cli import main
    from horizonseed_engine.intelligence_run_record import verify_output

    doc = document_from_text("sample", table([("Cost", "$2", "$3")]))
    monkeypatch.setattr("horizonseed_engine.ingestion.ingest", lambda path, **kw: doc)
    out = tmp_path / "result.json"
    record = tmp_path / "record.json"
    assert main(["analyse-integrated", "sample.pdf", "--json", str(out), "--run-record", str(record)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["table_discovery"]["comparisons"]
    saved = json.loads(record.read_text(encoding="utf-8"))
    assert verify_output(saved, out.read_bytes())
    assert not verify_output(saved, out.read_bytes() + b" ")
    saved["documents"][0]["doc_id"] = "changed"
    assert not verify_output(saved, out.read_bytes())


def test_cli_refuses_overlapping_outputs(tmp_path):
    from horizonseed_engine.cli import main

    path = tmp_path / "source.txt"
    path.write_text("original", encoding="utf-8")
    assert main(["analyse-integrated", str(path), "--json", str(path)]) == 2
    assert path.read_text(encoding="utf-8") == "original"


def test_unstated_resource_scope_stays_indeterminate():
    result = run_integrated([("plan", "The Ministry will allocate 40 units of grid capacity in 2030 for housing. "
                             "Grid capacity is limited to 30 units of grid capacity in 2030.")])
    finding, = [f for f in result["intelligence_findings"] if f["kind"] == "constraint.feasibility"]
    assert finding["status"] == "INDETERMINATE"
    assert "Common scope is not established." in finding["assumptions"]
