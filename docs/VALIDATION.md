# Validation of the sanitized baseline

This baseline deliberately retains two stale `5% tolerance` expectations for the
separate maintenance commit. The saved pre-change and current gate have identical
ASTs and return the same 4% rejection. The threshold is 0.04.

Before two additional synthetic scorer checks were added, the public selection
recorded 300 passes and these two failures. A locally verified maintenance variant
recorded 304 passes, but that correction is not yet in this baseline commit.
Do not describe this baseline as having a green suite.

Dependencies installed in a new isolated Windows CPython 3.12.14 environment.
Mandatory runtime imports and the package consistency check passed. The exact
observed versions are in `observed_environment.json`; it is not a lockfile.
Optional PDF/embedding features, live model access and other platforms were not
tested. No R2, live rerun or false-negative recovery is claimed.

The offline wrapper blocks Python socket connections, removes provider keys,
disables embedding imports and uses local model stubs. It is not an OS sandbox.
Private-corpus and archive-dependent checks are excluded; see `CHANGES.md`.
