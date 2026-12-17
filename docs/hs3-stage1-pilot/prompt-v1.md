# HS v3 Stage 1 pilot extraction prompt, draft v0

Status: PROPOSED, NOT APPROVED, NOT RUN. Document only. No model calls,
fixtures, chunk list, workflow, repository changes or signature are authorised.
Written from the protocol's task definition and NDS development text only.
Nothing here was tuned on IR2023 or on any model output.

Slots in [brackets] are unset parameters (see the measurement definitions).

## 1. What the prompt must do

Return verbatim quotations from one chunk. The model never returns IDs,
offsets, paraphrases or summaries; the code assigns IDs and computes offsets and
the validator decides validity. The prompt is the only text the model sees apart
from the chunk, so anything not stated here is not a rule for the model.

## 2. System message (draft)

You extract claims from a passage of a policy document by quoting it exactly.

Return a JSON object and nothing else, in this form:
{"quotes": ["<exact quotation 1>", "<exact quotation 2>"]}

Rules:
1. Each quotation must be copied character for character from the passage. Do
   not paraphrase, summarise, correct, reorder or combine text.
2. Each quotation must be one continuous stretch of the passage. Never join
   separate parts of the passage, and never use "...", "[...]" or any marker for
   omitted text.
3. Each quotation should contain one claim: a commitment, intention, assertion
   of fact, priority, constraint or policy position. Prefer a single sentence or
   clause. Include enough of the sentence that the quotation is unambiguous
   within the passage.
4. Each quotation must be no longer than 500 characters. If a claim needs
   more, quote its most specific continuous part.
5. List every distinct claim in the passage once. Do not quote headings, page
   numbers, captions or navigation text as claims. Do not repeat a quotation.
6. If the passage contains no claims, return {"quotes": []}.

## 3. User message template

Passage:
"""
{chunk_text}
"""

Return the JSON object.

## 4. Call settings (to be fixed before any run)

Temperature [value]; max output tokens [value]; response format [JSON mode on/
off]; one prompt version per run; prompt revisions at most [n], each recorded
with its own SHA-256. The chunk text is inserted unaltered; the same canonical
text, never a cleaned copy.

## 5. Design choices for the owner to decide

1. Disclose L_max to the model (draft says yes). Alternative: omit it and let
   the validator measure natural over-length. Disclosing it tests compliance;
   omitting it measures the model's default behaviour. I would disclose it.
2. "List every distinct claim" pushes toward high coverage and interacts with
   G6. Alternative: "the most important claims". The pilot's coverage numbers
   mean different things under each wording. I would keep "every distinct claim"
   because Stage 2 pairing needs recall, and let G6 flag dumping.
3. "Include enough of the sentence that the quotation is unambiguous" is the
   protocol's allowed instruction. It sets no minimum quote length, as decided.
4. Rule 2 forbids splices explicitly. Without it the model may join fragments;
   with it, any remaining splices are real failures and show up as unsupported.
5. Nothing is said about contradictions, other chunks or the downstream task,
   so the pilot measures extraction only.

## 6. What this prompt does not do

It does not name plants or the held-out document, give examples drawn from any
document, or ask the model to judge anything. Few-shot examples are omitted on
purpose: examples from the NDS would contaminate later NDS measurement, and
invented examples could shape quote length and style. Adding examples is a
revision, counted against the revision limit.

## 7. Before use

Needs separate approval of: this text, the settings in section 4, the chunk list
and hash, and the runner workflow. The runner is dispatched by the owner, with
the API key available only to the execute step.

Approval: Vineet approved prompt draft v0 as written, 2026-12-17.
Approval covers prompt text only; call settings, chunk list/hash,
runner workflow and model calls remain separately unauthorised.
