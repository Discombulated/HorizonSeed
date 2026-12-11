# Run 27 v2.6 plant insertion-form decision

**2026-12-11: amended by explicit decision, not an original rule**

This decision governs the insertion representation used when constructing the Run 27 v2.6 fixture documents. It records a deliberate protocol choice; it is not an interpretation of an existing separator rule.

## Plant insertion form

At each registered sentence-end offset, insert exactly one ASCII space followed by the registered plant sentence:

`source[:offset] + " " + plant + source[offset:]`

This is the insertion form used by the certified inventory, registry revalidation, and post-insertion integrity checks. The registry, selected candidates, rankings, offsets, and chunk geometry remain unchanged.

## No wrapping

Do not wrap the inserted sentence. This explicitly overrides the active v2.5 instruction to wrap inserted plant text to the same hard-wrap width and paragraph convention as neighbouring body text, for inserted text only. The inserted string must remain contiguous at its registered span.

## Sentence-end placements within paragraphs

The earlier instruction that plant insertions occur only at "paragraph boundaries" is amended to permit the certified sentence-end placements within paragraphs. The registered sentence-end offset is authoritative. Existing exclusions remain in force: do not insert inside list items, call-out boxes (including the Monroe Doctrine box), chart labels, captions, or tables.

## Controls

C2 and C3 retain their registered insertion form of one ASCII space followed by the control sentence. C1 retains its registered insertion form of two newline characters followed by the control sentence (`"\n\n" + sentence`), as accepted under PR #30. C1 is an explicit exception: replacing its paragraph separator with a space would attach it to the preceding partner bullet, violate accepted rule R3, and invalidate its frozen placement digest.

## Formatting limitation and audit field

An inserted plant sentence remains on the source line at its insertion point. That line is therefore longer than the surrounding hard-wrapped lines (typically about 92–100 characters). Plants and controls C2/C3 share this formatting cue. C1 differs because it begins a separate paragraph. The fixture manifest records `line_length_containing_insertion`, `original_line_length`, and the paragraph median line length for every modified document so this limitation is auditable.

## Scope

This decision changes no registry content, rankings, offsets, candidate selections, or chunk geometry. It does not reopen the freeze script or registry. It does not authorize review-context construction, prompt rendering, request scheduling, v2.6 activation, model calls, or an experiment run.
