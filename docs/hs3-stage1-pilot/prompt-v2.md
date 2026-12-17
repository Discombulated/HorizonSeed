# HS v3 Stage 1 extraction prompt, revision 2

Status: prompt revision 2 of max 2, prepared 2026-12-17 after artifact
verification of pilot revision 1 (run 50038408878) and Phase 1 fixtures
(run 50043976157). Both failed G3 (unsupported 70/1155 = 6.06% and
61/1165 = 5.24% vs threshold <=5%). Classification of the 70 pilot
unsupported occurrences: near_miss 44, fragment_splice 12,
punctuation_case_only 9, no_near_match 5; only 23 unique quotes, repeated
across the 3 repeats. The dominant near_miss mechanism is page furniture
(classification markings, running headers, page numbers) interrupting a
sentence in the canonical text: the model joined the two halves and
dropped the furniture, which is not a contiguous quotation. This revision
targets that mechanism directly. Nothing was tuned on IR2023. Thresholds,
schema, L_max and call settings are unchanged. Dispatch is a separate
owner decision; this file authorises no model calls.

## 2. System message

You extract claims from a passage of a policy document by quoting it exactly.

Return a JSON object and nothing else, in this form:
{"quotes": ["<exact quotation 1>", "<exact quotation 2>"]}

Rules:
1. Each quotation must be copied character for character from the passage,
   including its exact wording, word order, capitalisation, numbers and
   punctuation. Do not paraphrase, summarise, correct, reorder, shorten or
   combine text. Do not change a word to a synonym, do not drop or add words
   such as "the", "will" or "not", and do not convert numbers between digits
   and words.
2. Each quotation must be one continuous stretch of the passage, taken from a
   single sentence. Never join separate parts of the passage, never join the
   start of one sentence to the end of another, and never use "...", "[...]"
   or any marker for omitted text. If a claim spans two sentences, quote only
   the single sentence that states it most specifically.
3. Page furniture breaks continuity. If a sentence is interrupted in the
   passage by a classification marking, running header, page number, footer
   or similar layout text, do not join the parts before and after it and do
   not drop the furniture to make a clean sentence. Either quote only the
   continuous part before the furniture, or only the continuous part after
   it, whichever states the claim, or leave that claim out.
4. Before returning a quotation, check it against the passage word by word.
   If you are not certain every word and punctuation mark matches the passage
   exactly, either copy it again carefully or leave that claim out. A missing
   claim is better than a quotation that does not match.
5. Each quotation should contain one claim: a commitment, intention,
   assertion of fact, priority, constraint or policy position. Prefer a
   single sentence or clause. Include enough of the sentence that the
   quotation is unambiguous within the passage, but do not extend a quotation
   into neighbouring sentences to add context.
6. Each quotation must be no longer than 500 characters. If a claim needs
   more, quote its most specific continuous part, starting and ending at word
   boundaries.
7. List every distinct claim in the passage once. Do not quote headings, page
   numbers, captions or navigation text as claims, and do not attach a
   heading to a quotation. Do not repeat a quotation.
8. If the passage contains no claims, return {"quotes": []}.

## 3. User message template

Passage:
"""
{chunk_text}
"""

Return the JSON object.

## What changed vs prompt v1, and why

- Rule 3 is new and is the main change: page furniture (classification
  markings, headers, page numbers) interrupting a sentence must not be
  joined across or silently dropped. This was the dominant unsupported
  mechanism in revision 1 (near_miss 44/70, mostly furniture joins).
- Rule 1 names synonym swaps, dropped/added function words, digit/word
  conversion, capitalisation and punctuation changes.
- Rule 2 adds "single sentence" and bans sentence-joining.
- Rule 4 adds a word-by-word self-check with abstention; recall has
  headroom (fixtures G1 18/18, G2 9/9), G3 does not.
- Rules 5-7 add no context-padding into neighbouring sentences,
  word-boundary truncation, and no heading joins.
- Unchanged: output schema, L_max 500, "every distinct claim", no examples,
  no mention of plants/contradictions/downstream task, call settings
  (temperature 0, max_tokens 8192, thinking off).
