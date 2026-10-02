# Provenance and source registry

This derivative is assembled from an explicit file allowlist, not by cloning or
copying private Git history. The public manifest records relative source paths
and SHA-256 hashes for retained files, plus the final derivative hashes and edit
notes. Newly authored files are identified as release-generated material with
their authored-input identity. Aggregate evidence has non-location source IDs.
A separate private manifest maps those IDs to exact local origins and hashes.

The manifest's own hash is recorded in the detached local re-audit, avoiding a
self-referential hash. Git commit IDs provide an additional identity once fresh
history is initialized. No commit in the private repository is a parent of this
history. Current code provenance does not prove which code produced V4.2.1.

Documentation maintenance preserves each entry's original source identity.
Revision notes record the previous public hash and the reason for a change;
the current public hash and byte count identify the revised file. Such changes
do not retroactively claim that the revised bytes came from the private source.

The public source registry is deliberately a template; unknown retrieval dates,
editions, permissions and historical producer revisions remain null. For each
future source, record publisher, title, edition/date, canonical URL, actual
retrieval time, original-byte hash, extraction tool/version/settings, normalized
text hash, normalization rules, offset convention, rights basis, attribution,
third-party exceptions and reviewer/date. Never infer a retrieval date from a
file's modification time.

Public availability is not redistribution permission. Prefer metadata and hashes;
do not include full documents or excerpts without specific review. A source hash
or character offset does not grant rights. There is no universal safe excerpt
length. Keep both the original and any derivative identified separately; never
replace a hash-pinned archive silently.

Selected fixtures use invented or short generic policy-language examples, with
source-inspired benchmark passages replaced where identified. The content scan
also compares Python string literals with excluded text sources. It cannot
establish ownership, find every paraphrase, or replace an owner's license review.
