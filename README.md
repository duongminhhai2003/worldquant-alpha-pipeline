# WorldQuant Alpha Pipeline

A public, dependency-free Python scaffold for a class-based alpha research workflow. The project includes reusable local adapters, a runnable demo, and no live BRAIN connection by default.

## Run demo and tests

Requires Python 3.11+. From the repository root:

```bash
# Linux/macOS
PYTHONPATH=src python -m alpha_pipeline
PYTHONPATH=src python -m unittest discover -s tests -v
```

```powershell
# Windows PowerShell
$env:PYTHONPATH = "src"
python -m alpha_pipeline
python -m unittest discover -s tests -v
```

The demo uses in-memory fakes and sends no requests.

## Main components

- `AlphaExpressionGenerator`: reproducible, bounded expression generation from validated field metadata; caps repeated fields and formula signatures.
- `SQLiteFormWriter` / `SQLiteFormRepository`: batch-write legacy `mytable(id, object_data)` forms and read with indexed keyset pagination (`id > cursor`) rather than expensive `OFFSET` scans.
- `AlphaPayloadFactory`: builds validated Regular/Super simulation payloads and shared settings.
- `AlphaWorkflow`: coordinates form batches, multi-simulation, evaluation, submission, and checkpoints.
- `ThresholdEvaluator`: configurable Sharpe/Fitness/turnover/correlation policy; missing required metrics fail closed.
- `SQLiteProgressStore`: persists the last processed row ID with monotonic updates so stale workers cannot move progress backwards.
- `BrainAuthenticator`: checks BRAIN session expiry and handles the official interactive persona/biometric challenge.

The demo has in-memory implementations. To use the authenticator, construct `BrainAuthenticator` and pass it to `SessionManager`; call `ensure_authenticated()` before API work. The same authenticator instance exposes `request_json()` for adapters so they share its in-memory cookie session. When BRAIN requests persona verification, the adapter prints the challenge URL, waits for you to finish biometric verification yourself, then polls for success. It does not open or automate the browser, emulate biometrics, or bypass the challenge. Credentials are prompted in the terminal and are not written to disk; the authenticated cookie session exists only for this process.

The simulation and submission ports still need concrete BRAIN adapters before live workflow execution. Validate current API behavior and submission rules before enabling live requests. Use bounded batches/concurrency in line with BRAIN rate limits.

## Authentication and submission safety

If interactive authentication fails, the workflow should stop without advancing the checkpoint. Make submission retries idempotent: check BRAIN state before retrying an ambiguous request. Run the server-side eligibility/correlation checks again before a live submission; local thresholds are only an initial filter.

This is an independently written scaffold based on the described workflow, not a copy of upstream implementation files. Port only code you are authorized to reuse.
