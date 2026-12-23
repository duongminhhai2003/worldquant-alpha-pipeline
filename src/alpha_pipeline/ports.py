from collections.abc import Sequence
from typing import Protocol

from .domain import (
    AlphaCandidate,
    EvaluationDecision,
    FormRecord,
    RunProgress,
    SimulationResult,
    SubmissionResult,
)


class Authenticator(Protocol):
    def is_session_valid(self) -> bool: ...

    def reauthenticate_interactively(self) -> bool:
        """Wait for the user to complete the official interactive login flow."""
        ...


class FormRepository(Protocol):
    def get_batch(self, cursor: int, limit: int) -> Sequence[FormRecord]: ...


class Simulator(Protocol):
    def simulate_batch(self, candidates: Sequence[AlphaCandidate]) -> Sequence[SimulationResult]: ...


class Evaluator(Protocol):
    def evaluate(self, result: SimulationResult) -> EvaluationDecision: ...


class Submitter(Protocol):
    def submit(self, result: SimulationResult) -> SubmissionResult: ...


class ProgressStore(Protocol):
    def load(self, run_key: str) -> RunProgress: ...

    def save(self, run_key: str, progress: RunProgress) -> None: ...
