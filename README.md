# WorldQuant Alpha Pipeline

A public, dependency-free Python scaffold for organizing an alpha research workflow with explicit interfaces and small, testable classes. It includes a runnable **demo** pipeline, not a live WorldQuant BRAIN integration.

## Workflow

`FormRepository -> SessionManager -> Simulator -> Evaluator -> Submitter -> ProgressStore`

`AlphaWorkflow` coordinates these ports. Regular and Super Alpha generation can be implemented as separate `AlphaGenerator` strategies without coupling them to simulation, evaluation, or submission.

## Run the demo and tests

Requires Python 3.11+; no third-party packages are needed. From the repository root:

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

The demo uses in-memory fakes and does not contact WorldQuant, log in, simulate remotely, or submit anything.

## Package layout

- `domain.py`: workflow data models and configuration.
- `ports.py`: protocols for authentication, forms, simulation, evaluation, submission, and checkpoints.
- `session.py`: session validation and an explicit interactive re-authentication boundary.
- `workflow.py`: resumable end-to-end orchestration.
- `demo.py`: in-memory adapters for local demonstration.
- `tests/`: focused workflow behavior tests.

## Integrating BRAIN

Implement the protocols in `ports.py` in separate adapter modules. Keep credentials and session material out of source control; use a protected local secret/session store. A real auth adapter must pause for the user to complete the official interactive login and biometric challenge when required. This project intentionally does not automate, emulate, or bypass biometric verification. Resume only after the adapter confirms a valid session.

Persist `RunProgress` atomically in the production `ProgressStore`. The submission adapter should check server-side alpha state before retrying so a crash after a successful submit cannot create duplicate work. Apply BRAIN rate limits and daily submission rules in the adapter/policy layer.

The existing upstream repository contains its own implementation and assumptions. This project is a clean architecture scaffold and does not copy its source files; port and validate only code you are authorized to reuse. Validate all API behavior against current BRAIN documentation before enabling live submissions.
