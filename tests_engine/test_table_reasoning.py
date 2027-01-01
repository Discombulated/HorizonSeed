import pytest

from horizonseed_engine.ingestion import document_from_text
from horizonseed_engine.integrated_pipeline import run_integrated
from horizonseed_engine.table_discovery import discover_tables
from horizonseed_engine.table_semantics import assess_cells
from horizonseed_engine.table_geometry import align_row


def layout(a="$12", b="$10"):
    return ("Institution: Library\nDefinition: Cost measure\n"
            "Denominator: visits\nBasis: nominal USD\n"
            + f"{'':24}{'FY 2021':>14}{'FY 2021':>14}\n"
            + f"{'Indicator':24}{'Actual':>14}{'Estimate':>14}\n"
            + f"{'Cost':24}{a:>14}{b:>14}\n")


def test_table_kernel_challenger_and_finding_share_cell_ids():
    result = run_integrated([("report", layout())])
    pair, = result["table_discovery"]["comparisons"]
    check, = [f for f in result["kernel"]["findings"] if f["rule_id"] == "table.plan_actual_variance"]
    challenge, = result["table_adversarial"]
    finding, = [f for f in result["intelligence_findings"] if f["kind"] == "plan_actual_variance"]
    assert check["subject_ids"] == pair["observation_ids"]
    assert check["verdict"] == "unknown"
    assert check["detail"]["difference"] == "2"
    assert challenge["hypothesis_id"] == check["detail"]["comparison_id"] == finding["comparison_id"]
    assert challenge["verdict"] == "undecidable_without_independent_evidence"
    assert not finding["discrepancy"]
    assert len(finding["cell_evidence"]) == len(finding["header_cell_evidence"]) == 2


@pytest.mark.parametrize("field,value", [("table_id", "other"), ("row_id", "other"),
    ("year", 2022), ("unit", "%"), ("institution", "other"), ("definition", "gross"),
    ("denominator", "customers"), ("basis", "revised"), ("qualifiers", ["revised"]),
    ("footnote_marker", True)])
def test_semantic_changes_block_comparison(field, value):
    doc = document_from_text("report", layout())
    a, b = discover_tables(doc)["observations"]
    b[field] = value
    assert assess_cells(a, b)["blockers"]
    assert not assess_cells(a, b)["discrepancy_eligible"]


def test_explicit_role_definitions_and_footnotes_abstain():
    text = "Institution: Library\nActual denominator: visits\nEstimate denominator: users\n" + layout()
    result = discover_tables(document_from_text("report", text))
    assert not result["comparisons"]
    assert result["abstentions"][0]["reason"] == "different_denominator"
    text = layout("$12¹", "$10") + "1 Revised figures exclude branch costs.\n"
    result = discover_tables(document_from_text("report", text))
    assert result["observations"][0]["footnotes"]
    assert result["abstentions"][0]["reason"] == "footnote review required"


def test_equal_values_are_checked_and_different_years_abstain():
    result = run_integrated([("report", layout("$10", "$10"))])
    assert not result["table_discovery"]["comparisons"]
    assert not result["table_adversarial"]
    text = layout().replace("FY 2021", "FY 2022", 1)
    result = discover_tables(document_from_text("report", text))
    assert not result["evaluated_pairs"]
    assert result["abstentions"][0]["reason"] == "no matching period"


def test_word_geometry_requires_unique_row_and_column_headers():
    def word(text, x, y):
        return {"text": text, "bbox": [x, y, x + 12, y + 8]}

    words = [word("2021", 100, 10), word("2021", 160, 10),
             word("actual", 100, 22), word("estimate", 160, 22),
             word("Cost", 10, 50), word("$12", 100, 50), word("$10", 160, 50)]
    boxes = align_row(words, "Cost", ["$12", "$10"], ["2021", "2021"], ["actual", "estimate"])
    assert boxes and boxes[0]["cell_word_bbox"] == [100, 50, 112, 58]
    assert align_row(words + [word("Cost", 10, 80), word("$12", 100, 80), word("$10", 160, 80)],
                     "Cost", ["$12", "$10"], ["2021", "2021"], ["actual", "estimate"]) is None


def test_pdf_without_geometry_abstains():
    doc = document_from_text("report", layout())
    doc.extraction_method = "pdftotext_layout"
    result = discover_tables(doc)
    assert not result["comparisons"]
    assert "unresolved_pdf_geometry" in result["abstentions"][0]["reason"]


def test_record_binds_runtime_and_output(tmp_path):
    from horizonseed_engine.intelligence_run_record import make_record, verify_output

    doc = document_from_text("report", layout())
    record = make_record([doc], b"{}", b"protocol", parameters={"l_max": 500}, artifact_path="result.json")
    assert record["version"] == "intelligence-run/2"
    assert "clean" in record["git"] and record["runtime"]["python"]
    assert record["parameters"]["l_max"] == 500
    assert record["output_artifact"] == {"path": "result.json", "bytes": 2}
    assert verify_output(record, b"{}") and not verify_output(record, b"{} ")
