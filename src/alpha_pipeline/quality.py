from dataclasses import dataclass
from math import isfinite

from .domain import EvaluationDecision, SimulationResult


@dataclass(frozen=True)
class QualityThresholds:
    min_sharpe: float
    min_fitness: float
    max_turnover: float | None = None
    max_self_corr: float | None = None
    max_prod_corr: float | None = None

    def __post_init__(self) -> None:
        for name in ("min_sharpe", "min_fitness"):
            if not isfinite(getattr(self, name)):
                raise ValueError(f"{name} must be finite")
        if self.max_turnover is not None and (not isfinite(self.max_turnover) or self.max_turnover < 0):
            raise ValueError("max_turnover must be finite and non-negative")
        for name in ("max_self_corr", "max_prod_corr"):
            value = getattr(self, name)
            if value is not None and (not isfinite(value) or not 0 <= value <= 1):
                raise ValueError(f"{name} must be finite and between 0 and 1")


class ThresholdEvaluator:
    """Fail-closed local quality gate; final eligibility remains a server-side check."""

    def __init__(self, thresholds: QualityThresholds) -> None:
        self._thresholds = thresholds

    def evaluate(self, result: SimulationResult) -> EvaluationDecision:
        failures: list[str] = []
        self._check_minimum("Sharpe", result.sharpe, self._thresholds.min_sharpe, failures)
        self._check_minimum("Fitness", result.fitness, self._thresholds.min_fitness, failures)
        self._check_maximum("Turnover", result.turnover, self._thresholds.max_turnover, failures)
        self._check_maximum("Self-correlation", result.self_corr, self._thresholds.max_self_corr, failures)
        self._check_maximum("Product-correlation", result.prod_corr, self._thresholds.max_prod_corr, failures)
        return EvaluationDecision(not failures, "; ".join(failures) if failures else "thresholds passed")

    @staticmethod
    def _check_minimum(name: str, value: float | None, threshold: float, failures: list[str]) -> None:
        if value is None or not isfinite(value):
            failures.append(f"{name} is missing or non-finite")
        elif value < threshold:
            failures.append(f"{name} {value:g} is below {threshold:g}")

    @staticmethod
    def _check_maximum(
        name: str,
        value: float | None,
        threshold: float | None,
        failures: list[str],
    ) -> None:
        if threshold is None:
            return
        if value is None or not isfinite(value):
            failures.append(f"{name} is missing or non-finite")
        elif value > threshold:
            failures.append(f"{name} {value:g} is above {threshold:g}")
