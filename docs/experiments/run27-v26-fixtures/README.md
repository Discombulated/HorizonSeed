# Run 27 v2.6 fixture set

Status: built and independently verified, pending Vineet's review.

- 50 plant fixtures, five in each of ten viable cells.
- 3 controls: C1 keeps its registered two-newline insertion; C2/C3 use one ASCII space.
- 1 untouched baseline, byte-identical to the canonical source.
- Two independent construction passes produced identical hashes.
- Independent verification passed; all 54 committed documents were fetched back and matched their constructed content and expected hashes.
- Maximum length: 63,139 characters (limit 63,140).
- Canonical SHA-256: 42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb
- Accepted registry SHA-256: ff81b9d8cb953ba91cfb43b963c1706ff1e0d127242858c2b51a05ce9c7043e6
- Plant registry SHA-256: aa248a6b1f57128d089317d1f309a3673337c91490bd1c4d71e84cdf5db9b066
- Production chunker commit: 58431f346eba8d23f6d990a365ccd4e223bdaf82

No inventory ZIP, model calls, API key, workflow dispatch, review contexts, prompt rendering, request schedule, v2.6 activation, or merge.

The Python verifier is included for repeat execution from a full repository checkout. The verification reported here was run independently in-session against the pinned production chunker semantics and all 54 committed files.
