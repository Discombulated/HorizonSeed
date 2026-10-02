import re
import difflib
from typing import Optional, Tuple


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _split_sentences(doc_text: str) -> list[Tuple[int, str]]:
    spans = []
    for m in re.finditer(r"[^.!?\n]+[.!?]?", doc_text):
        s = m.group(0).strip()
        if s:
            spans.append((m.start(), s))
    return spans


def _token_coverage(quote_tokens: set[str], sentence_tokens: set[str]) -> float:
    if not quote_tokens:
        return 0.0
    return len(quote_tokens & sentence_tokens) / len(quote_tokens)


def find_quote_in_doc(
    quote: str,
    doc_text: str,
    min_coverage: float = 0.75,
    min_token_overlap: float = 0.35,
) -> Optional[Tuple[str, int, float]]:
    if not quote or len(quote.strip()) < 12:
        return None

    sentences = _split_sentences(doc_text)
    q = _normalize_ws(quote)
    q_tokens = set(re.findall(r"[a-z0-9]{4,}", q))

    if not q_tokens:
        return None

    # Exact/partial substring first
    for pos, s in sentences:
        s_norm = _normalize_ws(s)
        if q in s_norm:
            return s, pos, 1.0

    # Fuzzy coverage fallback
    best = None
    for pos, s in sentences:
        s_norm = _normalize_ws(s)
        s_tokens = set(re.findall(r"[a-z0-9]{4,}", s_norm))

        if _token_coverage(q_tokens, s_tokens) < min_token_overlap:
            continue

        sm = difflib.SequenceMatcher(None, q, s_norm)
        matched_len = sum(b.size for b in sm.get_matching_blocks())
        coverage = matched_len / len(q) if q else 0.0

        if best is None or coverage > best[2]:
            best = (s, pos, coverage)

    if best and best[2] >= min_coverage:
        return best
    return None


if __name__ == "__main__":
    doc_text = (
        "The sixth carbon budget covers all sectors of the economy, including international "
        "aviation and shipping, consistent with the UK's net zero target. However, for the "
        "purpose of monitoring delivery against interim milestones, international aviation "
        "and shipping emissions are not currently included within the carbon budgets themselves, "
        "an approach that will be kept under review."
    )

    tests = [
        "the sixth carbon budget covers all sectors of the economy, including international aviation and shipping",
        "international aviation and shipping emissions are not currently included within the carbon budgets",
        "the government has fully funded aviation decarbonisation through 2040",
    ]

    for i, q in enumerate(tests, 1):
        result = find_quote_in_doc(q, doc_text)
        if result:
            _, pos, cov = result
            print(f"quote_{i}: MATCH coverage={cov:.2f} position={pos}")
        else:
            print(f"quote_{i}: NO MATCH")