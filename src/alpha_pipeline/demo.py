from hashlib import sha256
from collections.abc import Sequence

from .domain import (
    AlphaCandidate,
    EvaluationDecision,
    FormRecord,
    PipelineConfig,
    RunProgress,
    SimulationResult,
    SubmissionResult,
)
from .ports import Authenticator
from .session import SessionManager
from .workflow import AlphaWorkflow


class DemoAuthenticator:
    def is_session_valid(self) -> bool:
        return True

    def reauthenticate_interactively(self) -> bool:
        return False


class DemoForms:
    def __init__(self, expressions: list[str]) -> None:
        self._records = [FormRecord(i, expression) for i, expression in enumerate(expressions, 1)]

    def get_batch(self, cursor: int, limit: int) -> list[FormRecord]:
        return [record for record in self._records if record.cursor > cursor][:limit]


class DemoSimulator:
    def simulate_batch(self, candidates: Sequence[AlphaCandidate]) -> list[SimulationResult]:
        return [
            SimulationResult(
                candidate=candidate,
                alpha_id=sha256(candidate.expression.encode("utf-8")).hexdigest()[:10],
                sharpe=1.8,
                fitness=1.2,
            )
            for candidate in candidates
        ]


class DemoEvaluator:
    def evaluate(self, result: SimulationResult) -> EvaluationDecision:
        approved = result.sharpe is not None and result.fitness is not None
        return EvaluationDecision(approved, "demo metrics available" if approved else "missing demo metrics")


class DemoSubmitter:
    def submit(self, result: SimulationResult) -> SubmissionResult:
        return SubmissionResult(result.alpha_id, True, "demo only; nothing sent to BRAIN")


class DemoProgressStore:
    def __init__(self) -> None:
        self._progress: dict[str, RunProgress] = {}

    def load(self, run_key: str) -> RunProgress:
        return self._progress.get(run_key, RunProgress())

    def save(self, run_key: str, progress: RunProgress) -> None:
        self._progress[run_key] = progress


def create_demo_workflow() -> AlphaWorkflow:
    auth: Authenticator = DemoAuthenticator()
    return AlphaWorkflow(
        forms=DemoForms(["rank(ts_mean(close, 20))", "rank(-ts_delta(volume, 5))"]),
        sessions=SessionManager(auth),
        simulator=DemoSimulator(),
        evaluator=DemoEvaluator(),
        submitter=DemoSubmitter(),
        progress_store=DemoProgressStore(),
    )


def main() -> None:
    report = create_demo_workflow().run(PipelineConfig(region="USA", delay=1))
    print("Demo complete (no BRAIN API requests were made).")
    print(report)


if __name__ == "__main__":
    main()
