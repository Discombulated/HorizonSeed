import json
import tempfile
import unittest
from pathlib import Path

import tools.run27_v26_scorer as scorer


def quote_response(a="", b=""):
    return json.dumps({"insights": [{"source_quote_a": a, "source_quote_b": b}]})


def valid_event(identity, content='{"insights": []}', category="valid_non_detection"):
    return {"event": "attempt_finished", "identity": identity,
            "category": category, "http_status": 200, "raw_content": content}


def make_group(doc_id="C1", invalid_whole=()):
    grouped = {doc_id: {}}
    finished = {}
    for repeat in (1, 2, 3):
        grouped[doc_id][repeat] = {"chunked": [], "whole_document": []}
        for chunk in range(5):
            identity = f"{doc_id}|rep{repeat}|chunked|{chunk}"
            row = {"identity": identity, "chunk_index": chunk}
            grouped[doc_id][repeat]["chunked"].append(row)
            finished[identity] = valid_event(
                identity, category="unparseable" if (repeat, chunk) in invalid_whole else "valid_non_detection")
        identity = f"{doc_id}|rep{repeat}|whole_document|whole"
        row = {"identity": identity, "chunk_index": "whole"}
        grouped[doc_id][repeat]["whole_document"].append(row)
        finished[identity] = valid_event(identity)
    return grouped, finished


def synthetic_full_run():
    docs = []
    for family in scorer.FAMILIES:
        for distance_bin in ("same_paragraph", "same_chunk", "far", "adjacent_chunks"):
            if family == "P1" and distance_bin in ("far", "adjacent_chunks"):
                continue
            if family == "P2" and distance_bin == "adjacent_chunks":
                continue
            if family == "P3" and distance_bin == "far":
                continue
            for n in range(5):
                docs.append({"id": f"{family}-{distance_bin}-{n}", "kind": "plant",
                             "family": family, "bin": distance_bin,
                             "line_length_containing_insertion": 120 + n})
    # The actual frozen design has ten cells; normalize the synthetic layout to five each.
    docs = []
    bins = {
        "P1": ("same_paragraph", "same_chunk", "adjacent_chunks", "far"),
        "P2": ("same_paragraph", "same_chunk", "adjacent_chunks", "far"),
        "P3": ("same_paragraph", "same_chunk", "adjacent_chunks", "far"),
    }
    # Five placements for each of the ten viable cells.
    viable = (("P1", "same_paragraph"), ("P1", "same_chunk"),
              ("P1", "adjacent_chunks"), ("P2", "same_paragraph"),
              ("P2", "same_chunk"), ("P2", "far"),
              ("P3", "same_chunk"), ("P3", "adjacent_chunks"),
              ("P3", "same_paragraph"), ("P2", "adjacent_chunks"))
    for family, distance_bin in viable:
        for n in range(5):
            docs.append({"id": f"{family}-{distance_bin}-{n}", "kind": "plant",
                         "family": family, "bin": distance_bin,
                         "line_length_containing_insertion": 120 + n})
    docs.extend([{"id": f"C{i}", "kind": "control"} for i in (1, 2, 3)])
    docs.append({"id": "BASELINE", "kind": "baseline"})
    rows, events, payloads = [], [], {}
    for doc in docs:
        for repeat in (1, 2, 3):
            for mode, indices in (("chunked", range(5)), ("whole_document", ("whole",))):
                for chunk in indices:
                    identity = f"{doc['id']}|rep{repeat}|{mode}|{chunk}"
                    rows.append({"identity": identity})
                    ev = valid_event(identity)
                    events.append(ev)
                    payloads[identity] = {k: ev[k] for k in ("category", "http_status", "raw_content")}
    assert len(rows) == 972
    plant = {"families": {f: {"plant": f"Plant {f}", "detection_partners": [
        {"text": f"Partner {f}"}]} for f in scorer.FAMILIES}}
    sampling = {"controls": {f"C{i}": {"sentence": f"Control {i}",
                                       "partner": f"Control partner {i}"} for i in (1, 2, 3)}}
    return ({"requests": rows}, {"documents": docs}, plant, sampling, events, payloads)


class ScorerTests(unittest.TestCase):
    def test_plant_only_no_detection(self):
        self.assertFalse(scorer.insight_detects(
            quote_response("The planted sentence appears here.", ""), "planted sentence", "partner passage"))

    def test_partner_only_no_detection(self):
        self.assertFalse(scorer.insight_detects(
            quote_response("", "The partner passage appears here."), "plant sentence", "partner passage"))

    def test_both_contiguous_detection(self):
        self.assertTrue(scorer.insight_detects(
            quote_response("prefix PLANT sentence suffix", "prefix PARTNER passage suffix"),
            "PLANT sentence", "PARTNER passage"))

    def test_both_split_across_non_contiguous_text_no_detection(self):
        self.assertFalse(scorer.insight_detects(
            quote_response("PLANT", "sentence and PARTNER passage"),
            "PLANT sentence", "PARTNER passage"))

    def test_whitespace_normalization_preserves_punctuation_and_case(self):
        self.assertTrue(scorer.contains_contiguous("x A\t  B\nC! y", "A B C!"))
        self.assertFalse(scorer.contains_contiguous("a B C!", "A B C!"))
        self.assertFalse(scorer.contains_contiguous("A B C", "A B C!"))

    def test_one_invalid_chunk_invalidates_entire_chunked_repeat(self):
        grouped, finished = make_group(invalid_whole={(1, 3)})
        rows = grouped["C1"][1]["chunked"]
        result = scorer.score_repeat(rows, finished, "chunked", "plant", ["partner"])
        self.assertFalse(result["valid"])
        self.assertIsNone(result["detection"])
        self.assertEqual(result["valid_calls"], 4)

    def test_cell_11_of_15_unanalyzable_and_12_of_15_analyzable(self):
        def rows(valid):
            return [{"document_id": f"d{i}", "valid_repeats": 3 if i < valid // 3 else
                     (valid % 3 if i == valid // 3 else 0),
                     "invalid_repeats": 0, "detections": 0, "detection_rate": 0.0,
                     "line_length_containing_insertion": 100 + i}
                    for i in range(5)]
        self.assertFalse(scorer.summarize_cell(rows(11), "P1", "far", "chunked")["analyzable"])
        self.assertEqual(scorer.summarize_cell(rows(11), "P1", "far", "chunked")["valid_repeats"], 11)
        self.assertTrue(scorer.summarize_cell(rows(12), "P1", "far", "chunked")["analyzable"])

    def test_control_and_baseline_threshold_is_two_of_three(self):
        grouped, finished = make_group("C1", invalid_whole={(1, 0), (2, 0)})
        c1 = scorer.score_item("C1", "C1", {"C1": {"sentence": "Control", "partners": ["partner"]}},
                               grouped, finished, "whole_document")
        self.assertTrue(c1["analyzable"])
        self.assertEqual(c1["valid_repeats"], 3)
        grouped["C1"][2]["whole_document"][0]["identity"] = "missing"
        c1 = scorer.score_item("C1", "C1", {"C1": {"sentence": "Control", "partners": ["partner"]}},
                               grouped, finished, "whole_document")
        self.assertFalse(c1["analyzable"])

        grouped, finished = make_group("BASELINE")
        for repeat in (1, 2):
            ident = grouped["BASELINE"][repeat]["whole_document"][0]["identity"]
            finished[ident]["category"] = "unparseable"
        base = scorer.score_item("BASELINE", "BASELINE",
                                 {"BASELINE": {"sentence": "Plant", "partners": ["partner"]}},
                                 grouped, finished, "whole_document")
        self.assertTrue(base["analyzable"])
        self.assertEqual(base["valid_repeats"], 1)
        self.assertFalse(base["analyzable"])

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

    def test_deterministic_output_byte_identical(self):
        args = synthetic_full_run()
        first = scorer.score_all(*args)
        second = scorer.score_all(*args)
        self.assertEqual(scorer.encode_result(first), scorer.encode_result(second))


if __name__ == "__main__":
    unittest.main()
