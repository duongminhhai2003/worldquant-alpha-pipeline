import unittest

from alpha_pipeline.domain import (
    AlphaCandidate,
    EvaluationDecision,
    PipelineConfig,
    RunProgress,
    SimulationResult,
    SubmissionResult,
)
from alpha_pipeline.session import SessionManager, SessionRequiredError
from alpha_pipeline.workflow import AlphaWorkflow


class FakeAuth:
    def __init__(self, valid: bool, reauth_result: bool = True) -> None:
        self.valid = valid
        self.reauth_result = reauth_result
        self.reauth_calls = 0

    def is_session_valid(self) -> bool:
        return self.valid

    def reauthenticate_interactively(self) -> bool:
        self.reauth_calls += 1
        self.valid = self.reauth_result
        return self.reauth_result


class FakeForms:
    def get_batch(self, start: int, limit: int) -> list[str]:
        return ["expr-a", "expr-b"][start : start + limit]


class FakeSimulator:
    def simulate(self, candidate: AlphaCandidate) -> SimulationResult:
        return SimulationResult(candidate, candidate.expression, 2.0, 1.2)


class FakeEvaluator:
    def evaluate(self, result: SimulationResult) -> EvaluationDecision:
        return EvaluationDecision(result.candidate.expression == "expr-a", "test decision")


class FakeSubmitter:
    def __init__(self) -> None:
        self.calls: list[str | None] = []

    def submit(self, result: SimulationResult) -> SubmissionResult:
        self.calls.append(result.alpha_id)
        return SubmissionResult(result.alpha_id, True, "ok")


class FakeProgress:
    def __init__(self) -> None:
        self.value = RunProgress()

    def load(self, run_key: str) -> RunProgress:
        return self.value

    def save(self, run_key: str, progress: RunProgress) -> None:
        self.value = progress


class WorkflowTests(unittest.TestCase):
    def test_expired_session_requires_successful_interactive_auth(self) -> None:
        auth = FakeAuth(valid=False)
        SessionManager(auth).ensure_authenticated()
        self.assertEqual(auth.reauth_calls, 1)
        self.assertTrue(auth.valid)

        failed_auth = FakeAuth(valid=False, reauth_result=False)
        with self.assertRaises(SessionRequiredError):
            SessionManager(failed_auth).ensure_authenticated()

    def test_workflow_submits_only_approved_alpha_and_saves_progress(self) -> None:
        submitter = FakeSubmitter()
        progress = FakeProgress()
        workflow = AlphaWorkflow(
            forms=FakeForms(),
            sessions=SessionManager(FakeAuth(valid=True)),
            simulator=FakeSimulator(),
            evaluator=FakeEvaluator(),
            submitter=submitter,
            progress_store=progress,
        )

        report = workflow.run(PipelineConfig(region="USA", delay=1, batch_size=2))

        self.assertEqual((report.processed, report.eligible, report.submitted, report.rejected), (2, 1, 1, 1))
        self.assertEqual(submitter.calls, ["expr-a"])
        self.assertEqual(progress.value.next_index, 2)

    def test_workflow_resumes_from_saved_index(self) -> None:
        progress = FakeProgress()
        progress.value = RunProgress(next_index=1)
        workflow = AlphaWorkflow(
            forms=FakeForms(),
            sessions=SessionManager(FakeAuth(valid=True)),
            simulator=FakeSimulator(),
            evaluator=FakeEvaluator(),
            submitter=FakeSubmitter(),
            progress_store=progress,
        )

        report = workflow.run(PipelineConfig(region="USA", delay=1, batch_size=2))

        self.assertEqual(report.processed, 1)
        self.assertEqual(report.next_index, 2)


if __name__ == "__main__":
    unittest.main()
