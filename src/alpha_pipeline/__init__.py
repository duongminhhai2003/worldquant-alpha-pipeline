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
from .forms import SQLiteFormRepository, SQLiteFormWriter
from .generation import AlphaExpressionGenerator, FieldDescriptor
from .payloads import AlphaPayloadFactory, BrainSimulationConfig
from .progress import SQLiteProgressStore
from .quality import QualityThresholds, ThresholdEvaluator
from .session import SessionManager, SessionRequiredError
from .workflow import AlphaWorkflow

__all__ = [
    "AlphaCandidate",
    "AlphaExpressionGenerator",
    "AlphaPayloadFactory",
    "AlphaWorkflow",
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
    "ThresholdEvaluator",
]
