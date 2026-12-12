import json
import tempfile
import unittest
from pathlib import Path

import tools.run27_v26_scorer as scorer


def response(a="", b=""):
    return json.dumps({"insights": [{"source_quote_a": a, "source_quote_b": b}]})


def event(identity, category="valid_non_detection", content='{"insights": []}'):
    return {"event": "attempt_finished", "identity": identity, "category": category,
            "http_status": 200, "raw_content": content}


def make_group(doc_id, invalid_chunks=(), invalid_whole=()):
    grouped, finished = {doc_id: {}}, {}
    for repeat in (1, 2, 3):
        grouped[doc_id][repeat] = {"chunked": [], "whole_document": []}
        for chunk in range(5):
            ident = f"{doc_id}|rep{repeat}|chunked|{chunk}"
            grouped[doc_id][repeat]["chunked"].append({"identity": ident, "chunk_index": chunk})
            finished[ident] = event(ident, "unparseable" if (repeat, chunk) in invalid_chunks
                                    else "valid_non_detection")
        ident = f"{doc_id}|rep{repeat}|whole_document|whole"
        grouped[doc_id][repeat]["whole_document"].append({"identity": ident, "chunk_index": "whole"})
        finished[ident] = event(ident, "unparseable" if repeat in invalid_whole else "valid_non_detection")
    return grouped, finished


def synthetic_full_run():
    # Entirely synthetic documents, schedule rows, ledger events, and response payloads.
    docs = []
    viable = (("P1", "same_paragraph"), ("P1", "same_chunk"),
              ("P1", "adjacent_chunks"), ("P1", "far"),
              ("P2", "same_paragraph"), ("P2", "same_chunk"),
              ("P2", "adjacent_chunks"), ("P2", "far"),
              ("P3", "same_chunk"), ("P3", "adjacent_chunks"))
    for family, distance_bin in viable:
        for n in range(5):
            docs.append({"id": f"{family}-{distance_bin}-{n}", "kind": "plant",
                         "family": family, "bin": distance_bin,
                         "line_length_containing_insertion": 120 + n})
    docs.extend({"id": f"C{i}", "kind": "control"} for i in (1, 2, 3))
    docs.append({"id": "BASELINE", "kind": "baseline"})
    rows, events, payloads = [], [], {}
    for doc in docs:
        for repeat in (1, 2, 3):
            for mode, indices in (("chunked", range(5)), ("whole_document", ("whole",))):
                for chunk in indices:
                    chunk_index = str(chunk) if mode == "chunked" else "whole"
                    ident = f"{doc['id']}|rep{repeat}|{mode}|{chunk_index}"
                    rows.append({
                        "identity": ident, "doc_id": doc["id"],
                        "doc_sha256": "0" * 64, "repeat": repeat,
                        "mode": mode, "chunk_index": chunk_index,
                        "chunk_span": [chunk * 14720, min(chunk * 14720 + 16000, 63020)] if mode == "chunked" else [0, 63020],
                        "prompt_sha256": "1" * 64, "prompt_chars": 100,
                        "schedule_order": len(rows),
                        "sort_digest": f"{len(rows):064x}",
                    })
                    ev = event(ident)
                    events.append(ev)
                    payloads[ident] = {k: ev[k] for k in ("category", "http_status", "raw_content")}
    plant = {"families": {f: {"plant": f"Plant {f}", "detection_partners": [
        {"text": f"Partner {f}"}]} for f in scorer.FAMILIES}}
    sampling = {"controls": {f"C{i}": {"sentence": f"Control {i}",
                                       "partner": f"Control partner {i}"} for i in (1, 2, 3)}}
    return {"requests": rows}, {"documents": docs}, plant, sampling, events, payloads


class ScorerTests(unittest.TestCase):
    def test_plant_only_no_detection(self):
        self.assertFalse(scorer.insight_detects(response("plant sentence", ""),
                                                "plant sentence", "partner passage"))

    def test_partner_only_no_detection(self):
        self.assertFalse(scorer.insight_detects(response("", "partner passage"),
                                                "plant sentence", "partner passage"))

    def test_both_contiguous_detection(self):
        self.assertTrue(scorer.insight_detects(
            response("prefix plant sentence suffix", "prefix partner passage suffix"),
            "plant sentence", "partner passage"))

    def test_both_split_across_non_contiguous_text_no_detection(self):
        self.assertFalse(scorer.insight_detects(
            response("plant", "sentence then partner passage"),
            "plant sentence", "partner passage"))

    def test_whitespace_normalization_edge_cases(self):
        self.assertTrue(scorer.contains_contiguous("x A\t  B\nC! y", "A B C!"))
        self.assertFalse(scorer.contains_contiguous("a B C!", "A B C!"))
        self.assertFalse(scorer.contains_contiguous("A B C", "A B C!"))

    def test_one_invalid_chunk_invalidates_entire_repeat(self):
        grouped, finished = make_group("C1", invalid_chunks={(1, 3)})
        result = scorer.score_repeat(grouped["C1"][1]["chunked"], finished,
                                     "chunked", "plant", ["partner"])
        self.assertFalse(result["valid"])
        self.assertIsNone(result["detection"])
        self.assertEqual(result["valid_calls"], 4)

    def test_cell_11_of_15_vs_12_of_15(self):
        def rows(valid):
            return [{"document_id": f"d{i}", "valid_repeats": 3 if i < valid // 3 else
                     (valid % 3 if i == valid // 3 else 0),
                     "invalid_repeats": 0, "detections": 0, "detection_rate": 0.0,
                     "line_length_containing_insertion": 100 + i} for i in range(5)]
        eleven = scorer.summarize_cell(rows(11), "P1", "far", "chunked")
        twelve = scorer.summarize_cell(rows(12), "P1", "far", "chunked")
        self.assertEqual(eleven["valid_repeats"], 11)
        self.assertFalse(eleven["analyzable"])
        self.assertEqual(twelve["valid_repeats"], 12)
        self.assertTrue(twelve["analyzable"])

    def test_control_and_baseline_two_of_three_threshold(self):
        grouped, finished = make_group("C1", invalid_whole=(1, 2))
        pairs = {"C1": {"sentence": "control", "partners": ["partner"]}}
        c1 = scorer.score_item("C1", "C1", pairs, grouped, finished, "whole_document")
        self.assertEqual(c1["valid_repeats"], 1)
        self.assertFalse(c1["analyzable"])
        finished["C1|rep2|whole_document|whole"]["category"] = "valid_non_detection"
        c1 = scorer.score_item("C1", "C1", pairs, grouped, finished, "whole_document")
        self.assertEqual(c1["valid_repeats"], 2)
        self.assertTrue(c1["analyzable"])

        grouped, finished = make_group("BASELINE", invalid_whole=(1, 2))
        base_pairs = {"P1": {"sentence": "plant", "partners": ["partner"]}}
        base = scorer.score_item("BASELINE", "P1", base_pairs, grouped, finished,
                                 "whole_document", threshold_override=2)
        self.assertEqual(base["valid_repeats"], 1)
        self.assertFalse(base["analyzable"])
        finished["BASELINE|rep2|whole_document|whole"]["category"] = "valid_non_detection"
        base = scorer.score_item("BASELINE", "P1", base_pairs, grouped, finished,
                                 "whole_document", threshold_override=2)
        self.assertEqual(base["valid_repeats"], 2)
        self.assertTrue(base["analyzable"])

    def test_hash_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input"
            path.write_bytes(b"actual")
            with self.assertRaises(scorer.ScoringError):
                scorer.read_pinned(path, "0" * 64)

    def test_missing_registry_field_halts(self):
        plant = {"families": {f: {"plant": f"Plant {f}", "detection_partners": [{"text": "p"}]}
                              for f in scorer.FAMILIES}}
        sampling = {"controls": {"C1": {"sentence": "C1", "partner": "p"},
                                 "C2": {"sentence": "C2", "partner": "p"},
                                 "C3": {"sentence": "C3"}}}
        with self.assertRaises(scorer.ScoringError):
            scorer.registry_pairs(plant, sampling)

    def test_synthetic_schedule_rows_match_real_row_format_string_chunk_indices(self):
        schedule, *_ = synthetic_full_run()
        self.assertEqual(set(schedule), {"requests"})
        required = {"identity", "doc_id", "doc_sha256", "repeat", "mode",
                    "chunk_index", "chunk_span", "prompt_sha256", "prompt_chars",
                    "schedule_order", "sort_digest"}
        self.assertEqual(len(schedule["requests"]), 972)
        for row in schedule["requests"]:
            self.assertEqual(set(row), required)
            self.assertIsInstance(row["repeat"], int)
            self.assertIsInstance(row["chunk_index"], str)
            self.assertIsInstance(row["chunk_span"], list)
            self.assertEqual(len(row["chunk_span"]), 2)
            if row["mode"] == "chunked":
                self.assertIn(row["chunk_index"], {"0", "1", "2", "3", "4"})
            else:
                self.assertEqual(row["chunk_index"], "whole")
        grouped = scorer.request_groups(schedule)
        self.assertEqual(len(grouped), 54)

    def test_score_all_cell_threshold_11_of_15_vs_12_of_15(self):
        def run_with_invalid_repeats(invalid_count):
            args = list(synthetic_full_run())
            ledger, payloads = args[4], args[5]
            target_docs = sorted(d["id"] for d in args[1]["documents"]
                                 if d.get("kind") == "plant"
                                 and d.get("family") == "P1" and d.get("bin") == "far")
            selected = [(doc_id, repeat) for doc_id in target_docs
                        for repeat in (1, 2, 3)][:invalid_count]
            for doc_id, repeat in selected:
                identity = f"{doc_id}|rep{repeat}|chunked|0"
                for event_row in ledger:
                    if event_row["identity"] == identity:
                        event_row["category"] = "unparseable"
                        payloads[identity]["category"] = "unparseable"
                        break
                else:
                    self.fail(f"Missing synthetic ledger event: {identity}")
            return scorer.score_all(*args)

        eleven = run_with_invalid_repeats(4)
        twelve = run_with_invalid_repeats(3)
        def target_cell(result):
            return next(cell for cell in result["cells"]
                        if cell["family"] == "P1"
                        and cell["distance_bin"] == "far"
                        and cell["mode"] == "chunked")
        cell11, cell12 = target_cell(eleven), target_cell(twelve)
        self.assertEqual(cell11["valid_repeats"], 11)
        self.assertEqual(cell11["invalid_repeats"], 4)
        self.assertEqual(cell11["threshold"], 12)
        self.assertFalse(cell11["analyzable"])
        self.assertIsNone(cell11["detections"])
        self.assertEqual(cell12["valid_repeats"], 12)
        self.assertEqual(cell12["invalid_repeats"], 3)
        self.assertEqual(cell12["threshold"], 12)
        self.assertTrue(cell12["analyzable"])
        self.assertEqual(len(cell12["placement_rates"]), 5)

    def test_determinism_byte_identical(self):
        args = synthetic_full_run()
        self.assertEqual(scorer.encode_result(scorer.score_all(*args)),
                         scorer.encode_result(scorer.score_all(*args)))


if __name__ == "__main__":
    unittest.main()
