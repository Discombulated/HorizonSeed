# Validation of the public derivative

On 2026-10-02, a newly created isolated Windows environment using CPython 3.12.14
installed the declared mandatory and test dependencies. The selected suite passed
**304 tests** with no failures or skips in 14.70 seconds in the preparation tree.
This is an observed clean-environment dependency installation and offline test
result on one machine, not a clean-machine or multi-platform guarantee.

`observed_environment.json` records installed versions, including transitive
dependencies. It is an observation, not a resolver lockfile. The direct packages
were Streamlit 1.64.0, OpenAI SDK 3.23.0, HTTPX 0.28.1, NumPy 2.5.3 and pytest
9.1.1. Mandatory imports were derived from the selected source, not copied from
an unrelated environment. Optional PyMuPDF and sentence-transformers were not
installed or validated in this environment.

Before the maintenance correction and two added synthetic scorer checks, the
selection had **300 passed, 2 failed**. The failures were precisely the two stale
5% wording assertions. Saved pre-change and current gate execution confirmed
identical 4% rejection behavior; their gate-function ASTs were also identical.
Only those two expectations were corrected. No engine threshold changed.

The test wrapper disables auto-loaded pytest plugins, removes provider keys from
subprocess environments, and blocks ordinary Python socket connections in the
test process and inherited Python workers. Embedding imports are disabled. This
is not an OS-level network sandbox. Model calls in integration fixtures are
stubbed. Deadline tests run synthetic local subprocesses with temporary state.

This selected suite has different coverage from the historical private
324-passed/2-failed suite. It excludes archive-dependent checks and two private
corpus cases. The synthetic scorer tests validate packaging, path configuration,
matching and miss accounting, not live discovery. See `CHANGES.md` for scope.


A subsequent GitHub Actions run executed this selected public offline suite on the
review branch `overnighthsfixer/fail-closed-evaluation`, using Ubuntu and CPython
3.12.16. At commit `e9a22985c9b3120f3cf16dd5ffe168051500789f`, **322 tests passed**
in 5.39 seconds. This is CI evidence for the review branch only; it does not
validate the unchanged `main` branch, live provider access, full private corpus,
PDF ingestion or production behavior. The review branch remains unmerged.

Not verified: live provider/model access, live end-to-end analysis, PDF ingestion,
optional embedding deduplication, other Python/OS versions, production deployment,
full private-corpus replay or R2 performance. 

The detached local re-audit binds the exact final candidate tree and records
final-location checks; it is retained outside this publishable directory to avoid
including private security inventory. The final manifest and Git identity bind
the candidate reviewed by the owner.


## Reliability repair CI run (2026-12-05)

The reliability and evaluation-integrity repair was exercised by GitHub Actions
on Ubuntu with CPython 3.12.16. The selected public offline suite passed
**322 tests** in **6.20 seconds** at code commit
`299a92725a5d83643b062a2fb9bb6e692701fa53`.

This run covers the code changes in the reliability repair branch. The later
README and field-note commits are documentation-only and do not change the
tested application code. The PR remains open as a draft.

The suite uses stubbed model responses. It verifies selected offline regression
paths for extraction, partial detection, judge failure handling, scenario
contracts, benchmark status accounting, metric naming and evidence-ledger
behaviour. It does not establish live NVIDIA-provider access, raw-document
recall, semantic accuracy, PDF ingestion, optional embedding behaviour,
production readiness or cross-platform compatibility.

The owner has confirmed that the previously exposed NVIDIA credentials have
been revoked. This is an owner confirmation, not independent provider-side
verification. A new live-test credential should be short-lived, stored only in
a protected secret mechanism, excluded from logs and repository files, and
revoked immediately after the authorized test.
