"""Class-based scaffold for an alpha research pipeline."""

from .brain_auth import BrainApiError, BrainAuthenticationError, BrainAuthenticator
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
from .forms import SQLiteFormRepository, SQLiteFormWriter
from .generation import AlphaExpressionGenerator, FieldDescriptor
from .payloads import AlphaPayloadFactory, BrainSimulationConfig
from .progress import SQLiteProgressStore
from .quality import QualityThresholds, ThresholdEvaluator
from .session import SessionManager, SessionRequiredError
from .workflow import AlphaWorkflow, SubmissionError

__all__ = [
    "AlphaCandidate",
    "AlphaExpressionGenerator",
    "AlphaPayloadFactory",
    "AlphaWorkflow",
    "BrainApiError",
    "BrainAuthenticationError",
    "BrainAuthenticator",
    "BrainSimulationConfig",
    "EvaluationDecision",
    "FieldDescriptor",
    "FormRecord",
    "PipelineConfig",
    "QualityThresholds",
    "RunProgress",
    "RunReport",
    "SQLiteFormRepository",
    "SQLiteFormWriter",
    "SQLiteProgressStore",
    "SessionManager",
    "SessionRequiredError",
    "SimulationResult",
    "SubmissionResult",
    "SubmissionError",
    "ThresholdEvaluator",
]
