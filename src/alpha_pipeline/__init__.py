"""Class-based scaffold for an alpha research pipeline."""

from .domain import (
    AlphaCandidate,
    EvaluationDecision,
    PipelineConfig,
    RunProgress,
    RunReport,
    SimulationResult,
    SubmissionResult,
)
from .session import SessionManager, SessionRequiredError
from .workflow import AlphaWorkflow

__all__ = [
    "AlphaCandidate",
    "AlphaWorkflow",
    "EvaluationDecision",
    "PipelineConfig",
    "RunProgress",
    "RunReport",
    "SessionManager",
    "SessionRequiredError",
    "SimulationResult",
    "SubmissionResult",
]
