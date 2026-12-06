#!/usr/bin/env python3
"""Mechanically classify the 25 previously failed Run 27 quote fields."""
from __future__ import annotations

import argparse
import difflib
import json
import re
import unicodedata
from pathlib import Path

TRANSLATION = str.maketrans({
    "‘": "'", "’": "'", "‛": "'",
    "“": '"', "”": '"', "„": '"',
    "–": "-", "—": "-", "\u00a0": " ",
})
FAILED_FIELDS = [
    ("A1", "source_quote_a"), ("A2", "source_quote_b"),
    ("A3", "source_quote_a"), ("A4", "source_quote_a"),
    ("A4", "source_quote_b"), ("A6", "source_quote_a"),
    ("A6", "source_quote_b"), ("A7", "source_quote_b"),
    ("A8", "source_quote_a"), ("A9", "source_quote_b"),
    ("A11", "source_quote_b"), ("A12", "source_quote_a"),
    ("A13", "source_quote_a"), ("A14", "source_quote_b"),
    ("B1", "source_quote_a"), ("B1", "source_quote_b"),
    ("B3", "source_quote_a"), ("B3", "source_quote_b"),
    ("B4", "source_quote_b"), ("B8", "source_quote_b"),
    ("B10", "source_quote_b"), ("B12", "source_quote_a"),
    ("B14", "source_quote_a"), ("B15", "source_quote_b"),
    ("B16", "source_quote_a"),
]


def norm(value: str) -> str:
    value = unicodedata.normalize("NFKC", str(value)).translate(TRANSLATION)
    value = re.sub(r"\s+", " ", value).strip().casefold()
    return re.sub(r"""[\s.,;:!?…'")\]}]+$""", "", value)


def tokens(value: str) -> list[str]:
    return re.findall(r"\d+(?:\.\d+)?%|[a-z0-9]+(?:'[a-z0-9]+)*", norm(value))


class SourceIndex:
    def __init__(self, source: str):
        self.normalized = norm(source)
        self.words = tokens(source)
        self.ngrams: dict[int, dict[tuple[str, ...], list[int]]] = {}
        for size in range(3, 9):
            index: dict[tuple[str, ...], list[int]] = {}
            for start in range(len(self.words) - size + 1):
                gram = tuple(self.words[start:start + size])
                index.setdefault(gram, []).append(start)
            self.ngrams[size] = index

    def exact(self, quote: str) -> bool:
        value = norm(quote)
        return bool(value) and value in self.normalized

    def ellipsis_stitch(self, quote: str) -> bool:
        parts = [
            part.strip(" \t\r\n.,;:!?")
            for part in re.split(r"\.{3,}|…", quote)
            if len(tokens(part)) >= 4
        ]
        return len(parts) >= 2 and sum(self.exact(part) for part in parts) >= 2

    @staticmethod
    def _lcs_length(left: list[str], right: list[str]) -> int:
        previous = [0] * (len(right) + 1)
        for token in left:
            current = [0]
            for index, other in enumerate(right, 1):
                current.append(
                    previous[index - 1] + 1 if token == other
                    else max(previous[index], current[-1])
                )
            previous = current
        return previous[-1]

    def single_span_token_coverage(self, quote: str) -> float:
        """Candidate-token recall within one local source window (max +4 words)."""
        query = tokens(quote)
        if not query:
            return 0.0
        anchors = []
        for size in range(min(5, len(query)), 2, -1):
            for query_start in range(len(query) - size + 1):
                gram = tuple(query[query_start:query_start + size])
                for source_start in self.ngrams.get(size, {}).get(gram, []):
                    anchors.append((query_start, source_start))
            if anchors:
                break
        best = 0.0
        for query_start, source_start in anchors:
            window_start = max(0, source_start - query_start - 3)
            window_end = min(len(self.words), source_start + (len(query) - query_start) + 3)
            window = self.words[window_start:window_end]
            best = max(best, self._lcs_length(query, window) / len(query))
        return best

    def joins_separate_source_spans(self, quote: str) -> bool:
        query = tokens(quote)
        spans = []
        for size in range(3, min(8, len(query)) + 1):
            for query_start in range(len(query) - size + 1):
                gram = tuple(query[query_start:query_start + size])
                # A numeric anchor such as "5% of GDP" is specific enough at
                # three tokens; other fragments must be at least four tokens.
                if size == 3 and not (
                    any(re.search(r"\d", word) for word in gram)
                    or any(word in {"allies", "partners"} for word in gram)
                ):
                    continue
                for source_start in self.ngrams.get(size, {}).get(gram, []):
                    spans.append((query_start, query_start + size,
                                  source_start, source_start + size))
        for first in spans:
            for second in spans:
                query_disjoint = first[1] <= second[0] or second[1] <= first[0]
                source_gap = max(
                    second[2] - first[3], first[2] - second[3], 0
                )
                if query_disjoint and source_gap > 5:
                    return True
        return False


def classify_quote(quote: str, raw_source: SourceIndex,
                   clean_source: SourceIndex) -> dict:
    exact_clean = clean_source.exact(quote)
    exact_raw = raw_source.exact(quote)
    coverage = clean_source.single_span_token_coverage(quote)
    if exact_clean:
        cause = "NORMALIZATION_RECOVERED" if exact_raw else "EXTRACTION_INTERLEAVE"
    elif clean_source.ellipsis_stitch(quote):
        cause = "MODEL_STITCH"
    elif coverage >= 0.95:
        cause = "MODEL_ALTERED"
    elif clean_source.joins_separate_source_spans(quote):
        cause = "MODEL_STITCH"
    else:
        cause = "MODEL_FABRICATED"
    return {
        "cause": cause,
        "exact_in_original_raw_source": exact_raw,
        "exact_in_cleaned_source": exact_clean,
        "single_span_candidate_token_coverage": round(coverage, 4),
    }


def extract_candidates(experiment: dict) -> dict[str, dict]:
    result: dict[str, dict] = {}
    counters = {"A_generic_four_class": 0, "B_exact_pass2": 0}
    for call in experiment.get("calls", []):
        arm = call.get("arm")
        if arm not in counters:
            continue
        raw = call.get("raw_content") or ""
        parsed = call.get("parsed_json")
        if not isinstance(parsed, dict):
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = {}
        findings = parsed.get("findings", parsed.get("insights", []))
        prefix = "A" if arm == "A_generic_four_class" else "B"
        for finding in findings:
            counters[arm] += 1
            result[f"{prefix}{counters[arm]}"] = finding
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--comparison", type=Path, required=True)
    parser.add_argument("--raw-source", type=Path, required=True)
    parser.add_argument("--clean-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("run27-quote-cause-audit.json"))
    args = parser.parse_args()

    experiment = json.loads(args.comparison.read_text(encoding="utf-8"))
    candidates = extract_candidates(experiment)
    raw_index = SourceIndex(args.raw_source.read_text(encoding="utf-8"))
    clean_index = SourceIndex(args.clean_source.read_text(encoding="utf-8"))
    rows = []
    for candidate_id, field in FAILED_FIELDS:
        candidate = candidates[candidate_id]
        quote = str(candidate.get(field, ""))
        result = classify_quote(quote, raw_index, clean_index)
        rows.append({
            "candidate_id": candidate_id,
            "field": field,
            "quote": quote,
            **result,
        })
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["cause"]] = counts.get(row["cause"], 0) + 1
    output = {
        "classification_rule": {
            "exact": "casefold + Unicode typography/whitespace normalization + terminal punctuation stripping; exact contiguous substring",
            "interleave": "exact in cleaned source, absent in original raw source",
            "normalization_recovered": "exact in both sources after trivial normalization; no longer a failure",
            "stitch": "two or more separate source spans joined, including ellipsis joins",
            "altered": "at least 95% of candidate content tokens retained in order within one local source window",
            "fabricated": "none of the above",
            "strict_grounding": "only exact contiguous matches count; altered/stitch/fabricated never pass",
        },
        "total_failed_fields": len(rows),
        "exact_matches_after_cleaning": sum(row["exact_in_cleaned_source"] for row in rows),
        "counts": counts,
        "rows": rows,
    }
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "total_failed_fields": len(rows),
        "exact_matches_after_cleaning": output["exact_matches_after_cleaning"],
        "counts": counts,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
