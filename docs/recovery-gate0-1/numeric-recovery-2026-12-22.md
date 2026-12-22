# Numeric and extraction recovery, 22 December 2026

Gate 1 remains open. No downstream reliability or release claim is made.

## Changes

- PDF correspondence and interpretation quality are now separate decisions.
  OCR and unreviewed native-text PDF input remain provisional. A declared review
  cannot establish reviewer independence, so it cannot authorize PDF proof
  promotion. Plain supplied text remains available to the historical diagnostic
  bridge with an explicit unassessed source-quality status.
- The local `numeric-review` command checks annotated original-text figures for
  tie-outs, sums, shares and pace. It checks literal units and declared comparison
  basis, quotes and hashes, and abstains when required evidence is unresolved.
  It does not independently establish the correctness of annotations.
- `numeric-score` compares results with separately supplied adjudications. It
  reports denominators, missing predictions, unresolved labels and unreviewed
  predictions. The program cannot certify reviewer independence or blindness.
- The new quality, numeric review and scoring tests are included in CI.

## Evidence and remaining work

The focused local suite passed 34 tests on each of Python 3.11 and 3.12. These
are synthetic and regression tests, not independent document validation.
The engine test step in [the preceding CI run](https://github.com/Discombulated/HorizonSeed/actions/runs/51109639841)
failed on both Python versions. The separate provenance test step passed.

Independent review has been requested in [issue 41](https://github.com/Discombulated/HorizonSeed/issues/41).
No review outcome is recorded. The C0134 date-versus-demand regression remains
covered by the existing tests, with independent adjudication still outstanding.

The source-identity and review register, independently adjudicated visual
examples, validated layout-preserving extraction, and a frozen fresh held-out
evaluation remain outstanding. No held-out documents were used for this work.
The annotated text command does not establish first-release PDF support.
