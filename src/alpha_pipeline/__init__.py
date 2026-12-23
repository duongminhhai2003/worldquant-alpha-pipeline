"""Class-based scaffold for an alpha research pipeline."""

from .domain import (
    AlphaCandidate,
    EvaluationDecision,
    FormRecord,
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
    "FormRecord",
    "PipelineConfig",
    "RunProgress",
    "RunReport",
    "SessionManager",
    "SessionRequiredError",
    "SimulationResult",
    "SubmissionResult",
]
