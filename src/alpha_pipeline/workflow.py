from .domain import (
    AlphaCandidate,
    PipelineConfig,
    RunProgress,
    RunReport,
)
from .ports import Evaluator, FormRepository, ProgressStore, Simulator, Submitter
from .session import SessionManager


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
            remaining = (
                config.batch_size
                if config.max_candidates is None
                else min(config.batch_size, config.max_candidates - processed)
            )
            self._sessions.ensure_authenticated()
            expressions = self._forms.get_batch(progress.next_index, remaining)
            if not expressions:
                break

            for expression in expressions:
                candidate = AlphaCandidate(
                    expression=expression,
                    region=config.region.upper(),
                    delay=config.delay,
                )
                self._sessions.ensure_authenticated()
                simulation = self._simulator.simulate(candidate)
                processed += 1

                decision = self._evaluator.evaluate(simulation)
                if decision.approved:
                    eligible += 1
                    self._sessions.ensure_authenticated()
                    result = self._submitter.submit(simulation)
                    submitted += int(result.submitted)
                else:
                    rejected += 1

                progress = RunProgress(next_index=progress.next_index + 1)
                self._progress_store.save(config.run_key, progress)

        return RunReport(
            processed=processed,
            eligible=eligible,
            submitted=submitted,
            rejected=rejected,
            next_index=progress.next_index,
        )
