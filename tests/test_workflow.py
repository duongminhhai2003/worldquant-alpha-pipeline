import unittest
from collections.abc import Sequence

from alpha_pipeline.domain import (
    AlphaCandidate,
    EvaluationDecision,
    FormRecord,
    PipelineConfig,
    RunProgress,
    SimulationResult,
    SubmissionResult,
)
from alpha_pipeline.session import SessionManager, SessionRequiredError
from alpha_pipeline.workflow import AlphaWorkflow, SubmissionError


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
    def __init__(self) -> None:
        self.records = [FormRecord(4, "expr-a"), FormRecord(9, "expr-b")]

    def get_batch(self, cursor: int, limit: int) -> list[FormRecord]:
        return [record for record in self.records if record.cursor > cursor][:limit]


class FakeSimulator:
    def __init__(self) -> None:
        self.batch_calls = 0

    def simulate_batch(self, candidates: Sequence[AlphaCandidate]) -> list[SimulationResult]:
        self.batch_calls += 1
        return [SimulationResult(candidate, candidate.expression, 2.0, 1.2) for candidate in candidates]


class FakeEvaluator:
    def evaluate(self, result: SimulationResult) -> EvaluationDecision:
        return EvaluationDecision(result.candidate.expression == "expr-a", "test decision")


class AlwaysApprovedEvaluator:
    def evaluate(self, result: SimulationResult) -> EvaluationDecision:
        return EvaluationDecision(True, "approved")


class FakeSubmitter:
    def __init__(self) -> None:
        self.calls: list[str | None] = []

    def submit(self, result: SimulationResult) -> SubmissionResult:
        self.calls.append(result.alpha_id)
        return SubmissionResult(result.alpha_id, True, "ok")


class FailedSubmitter:
    def submit(self, result: SimulationResult) -> SubmissionResult:
        return SubmissionResult(result.alpha_id, False, "rejected")


class FakeProgress:
    def __init__(self, cursor: int = 0) -> None:
        self.value = RunProgress(cursor)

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

    def test_workflow_uses_batch_simulation_and_submits_only_approved_alpha(self) -> None:
        submitter = FakeSubmitter()
        progress = FakeProgress()
        simulator = FakeSimulator()
        workflow = AlphaWorkflow(
            forms=FakeForms(),
            sessions=SessionManager(FakeAuth(valid=True)),
            simulator=simulator,
            evaluator=FakeEvaluator(),
            submitter=submitter,
            progress_store=progress,
        )

        report = workflow.run(PipelineConfig(region="USA", delay=1, batch_size=2))

        self.assertEqual((report.processed, report.eligible, report.submitted, report.rejected), (2, 1, 1, 1))
        self.assertEqual(submitter.calls, ["expr-a"])
        self.assertEqual(progress.value.cursor, 9)
        self.assertEqual(simulator.batch_calls, 1)

    def test_workflow_resumes_from_saved_row_cursor(self) -> None:
        progress = FakeProgress(cursor=4)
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
        self.assertEqual(report.next_cursor, 9)

    def test_run_key_separates_form_tags(self) -> None:
        base = PipelineConfig(region="USA", delay=1)
        tagged = PipelineConfig(region="USA", delay=1, form_tag="PP")
        self.assertNotEqual(base.run_key, tagged.run_key)

    def test_failed_submission_does_not_advance_checkpoint(self) -> None:
        progress = FakeProgress()
        workflow = AlphaWorkflow(
            forms=FakeForms(),
            sessions=SessionManager(FakeAuth(valid=True)),
            simulator=FakeSimulator(),
            evaluator=AlwaysApprovedEvaluator(),
            submitter=FailedSubmitter(),
            progress_store=progress,
        )

        with self.assertRaises(SubmissionError):
            workflow.run(PipelineConfig(region="USA", delay=1, batch_size=2))

        self.assertEqual(progress.value.cursor, 0)


if __name__ == "__main__":
    unittest.main()
