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
- `Simulator` port: accepts a whole batch so a BRAIN adapter can use multi-simulation rather than one network round trip per expression.

The demo has in-memory implementations. To connect BRAIN, implement the protocols in `ports.py` in separate adapter modules and pass those adapters to `AlphaWorkflow`. Validate API behavior and current submission rules before enabling live requests. Use bounded batches/concurrency in line with BRAIN rate limits.

## Authentication and safety

Keep credentials and session material out of source control. A production `Authenticator` must pause for the user to finish the official interactive login and biometric challenge, and return success only after confirming the session is valid. This project intentionally does not automate or bypass biometric verification. If authentication fails, the workflow stops without advancing the checkpoint.

Make submission retries idempotent: check BRAIN state before retrying an ambiguous request. Run the server-side eligibility/correlation checks again before a live submission; local thresholds are only an initial filter.

This is an independently written scaffold based on the described workflow, not a copy of upstream implementation files. Port only code you are authorized to reuse.
