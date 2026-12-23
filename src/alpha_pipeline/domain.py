from dataclasses import dataclass


@dataclass(frozen=True)
class PipelineConfig:
    region: str
    delay: int
    batch_size: int = 10
    max_candidates: int | None = None
    form_tag: str = ""

    def __post_init__(self) -> None:
        if not self.region.strip():
            raise ValueError("region must not be empty")
        if self.delay < 0:
            raise ValueError("delay must be non-negative")
        if self.batch_size < 1:
            raise ValueError("batch_size must be positive")
        if self.max_candidates is not None and self.max_candidates < 1:
            raise ValueError("max_candidates must be positive when set")

    @property
    def run_key(self) -> str:
        return f"{self.region.upper()}:{self.form_tag.upper()}:{self.delay}"


@dataclass(frozen=True)
class FormRecord:
    cursor: int
    expression: str

    def __post_init__(self) -> None:
        if self.cursor < 0:
            raise ValueError("cursor must be non-negative")
        if not self.expression.strip():
            raise ValueError("expression must not be empty")


@dataclass(frozen=True)
class AlphaCandidate:
    expression: str
    region: str
    delay: int


@dataclass(frozen=True)
class SimulationResult:
    candidate: AlphaCandidate
    alpha_id: str | None
    sharpe: float | None
    fitness: float | None
    turnover: float | None = None
    self_corr: float | None = None
    prod_corr: float | None = None


@dataclass(frozen=True)
class EvaluationDecision:
    approved: bool
    reason: str


@dataclass(frozen=True)
class SubmissionResult:
    alpha_id: str | None
    submitted: bool
    detail: str


@dataclass(frozen=True)
class RunProgress:
    cursor: int = 0

    def __post_init__(self) -> None:
        if self.cursor < 0:
            raise ValueError("cursor must be non-negative")


@dataclass(frozen=True)
class RunReport:
    processed: int
    eligible: int
    submitted: int
    rejected: int
    next_cursor: int
