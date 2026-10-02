# Security and data handling

This experimental application has not received a security certification. The
curated candidate excludes credentials and existing private Git history. The
earlier private audit identified two distinct NVIDIA credential literals;
their revocation/rotation status is unknown. The owner must handle them through
the provider account. Replacement values should never be shared here.

Use environment variables or local session input for credentials. Avoid the
legacy runner's `--api-key` argument: shell history and process listings can
expose it. `.gitignore` is a convenience, not a secret detector or access control.

Live calls can send the document, evidence and generated content to the provider.
Confirm authorization to transmit each input and review provider handling before
use. The public offline checks have no live model calls. Optional embedding
initialization may contact a model host when installed outside the offline guard.
The existing UI also references Google Fonts; a browser can contact that host.

Production memory, evidence-ledger and calibration paths remain repository-local
to preserve existing behavior. Benchmark state uses isolated run directories.
These are local files, not encrypted stores. Protect them with filesystem access
controls and an appropriate retention policy. Raw traces can contain document
text, prompts, parsed objects and model responses. Keep them private by default.

Do not attach raw documents, logs, traces, ledgers or credentials to public issues.
Use an invented minimal reproduction. No dedicated vulnerability-reporting email
or service is established for this local candidate; no address is invented here.

The accompanying local re-audit is a bounded pattern/content review, not proof
that all possible secrets, encodings, personal data or third-party material are
absent. Re-scan the exact intended tree and reachable history before any push.
