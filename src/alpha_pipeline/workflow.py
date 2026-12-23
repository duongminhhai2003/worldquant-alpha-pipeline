from .domain import (
    AlphaCandidate,
    PipelineConfig,
    RunProgress,
    RunReport,
)
from .ports import Evaluator, FormRepository, ProgressStore, Simulator, Submitter
from .session import SessionManager


class SubmissionError(RuntimeError):
    """Raised when an eligible alpha was not confirmed as submitted."""


class AlphaWorkflow:
    def __init__(
        self,
        forms: FormRepository,
        sessions: SessionManager,
        simulator: Simulator,
        evaluator: Evaluator,
        submitter: Submitter,
        progress_store: ProgressStore,
    ) -> None:
        self._forms = forms
        self._sessions = sessions
        self._simulator = simulator
        self._evaluator = evaluator
        self._submitter = submitter
        self._progress_store = progress_store

    def run(self, config: PipelineConfig) -> RunReport:
        progress = self._progress_store.load(config.run_key)
        processed = eligible = submitted = rejected = 0

        while config.max_candidates is None or processed < config.max_candidates:
            limit = (
                config.batch_size
                if config.max_candidates is None
                else min(config.batch_size, config.max_candidates - processed)
            )
            self._sessions.ensure_authenticated()
            records = list(self._forms.get_batch(progress.cursor, limit))
            if not records:
                break
            if len(records) > limit:
                raise ValueError("FormRepository returned more records than requested")

            previous_cursor = progress.cursor
            for record in records:
                if record.cursor <= previous_cursor:
                    raise ValueError("form cursors must be strictly increasing")
                previous_cursor = record.cursor

            candidates = [
                AlphaCandidate(record.expression, config.region.upper(), config.delay)
                for record in records
            ]
            self._sessions.ensure_authenticated()
            simulations = list(self._simulator.simulate_batch(candidates))
            if len(simulations) != len(records):
                raise RuntimeError("Simulator must return one ordered result per candidate")

            for record, candidate, simulation in zip(records, candidates, simulations, strict=True):
                if simulation.candidate != candidate:
                    raise RuntimeError("Simulator changed candidate ordering or identity")

                decision = self._evaluator.evaluate(simulation)
                if decision.approved:
                    eligible += 1
                    self._sessions.ensure_authenticated()
                    outcome = self._submitter.submit(simulation)
                    if not outcome.submitted:
                        raise SubmissionError(
                            f"Submission failed for {outcome.alpha_id or simulation.alpha_id}: "
                            f"{outcome.detail}"
                        )
                    submitted += int(outcome.submitted)
                else:
                    rejected += 1

                progress = RunProgress(cursor=record.cursor)
                self._progress_store.save(config.run_key, progress)
                processed += 1

        return RunReport(
            processed=processed,
            eligible=eligible,
            submitted=submitted,
            rejected=rejected,
            next_cursor=progress.cursor,
        )
