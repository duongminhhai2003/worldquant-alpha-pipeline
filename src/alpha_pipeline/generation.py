import random
import re
from dataclasses import dataclass
from math import isfinite, sqrt


@dataclass(frozen=True)
class FieldDescriptor:
    name: str
    data_type: str
    value_score: float = 1.0
    alpha_count: int = 0

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", self.name):
            raise ValueError(f"invalid field identifier: {self.name!r}")
        if self.data_type.upper() not in {"MATRIX", "VECTOR"}:
            raise ValueError("data_type must be MATRIX or VECTOR")
        if not isfinite(self.value_score) or self.value_score <= 0:
            raise ValueError("value_score must be finite and positive")
        if self.alpha_count < 0:
            raise ValueError("alpha_count must be non-negative")


class AlphaExpressionGenerator:
    """Generate bounded, reproducible starter expressions from validated field metadata."""

    _WINDOWS = (5, 10, 20, 60)
    _NUMBER = re.compile(r"\b\d+\b")

    def __init__(
        self,
        fields: list[FieldDescriptor],
        *,
        seed: int = 0,
        per_field_limit: int = 4,
        max_per_signature: int = 1,
    ) -> None:
        if not fields:
            raise ValueError("at least one field is required")
        if per_field_limit < 1 or max_per_signature < 1:
            raise ValueError("generation limits must be positive")
        self._fields = tuple(fields)
        self._rng = random.Random(seed)
        self._per_field_limit = per_field_limit
        self._max_per_signature = max_per_signature
        self._seen: set[str] = set()
        self._field_counts = {field.name: 0 for field in fields}
        self._weights = [field.value_score / (1 + sqrt(field.alpha_count) / 10) for field in fields]

    def generate(self, count: int) -> list[str]:
        if count < 0:
            raise ValueError("count must be non-negative")
        if count == 0:
            return []

        output: list[str] = []
        signature_counts: dict[str, int] = {}
        attempts = 0
        max_attempts = count * max(20, len(self._fields) * 8)
        while len(output) < count and attempts < max_attempts:
            attempts += 1
            field = self._rng.choices(self._fields, weights=self._weights, k=1)[0]
            if self._field_counts[field.name] >= self._per_field_limit:
                continue
            expression = self._build_expression(field)
            if expression in self._seen:
                continue
            signature = self._signature(expression)
            if signature_counts.get(signature, 0) >= self._max_per_signature:
                continue
            output.append(expression)
            self._seen.add(expression)
            signature_counts[signature] = signature_counts.get(signature, 0) + 1
            self._field_counts[field.name] += 1
        return output

    def _build_expression(self, field: FieldDescriptor) -> str:
        signal = (
            f"ts_backfill(vec_avg({field.name}), 20)"
            if field.data_type.upper() == "VECTOR"
            else f"ts_backfill({field.name}, 20)"
        )
        window = self._rng.choice(self._WINDOWS)
        template = self._rng.randrange(4)
        if template == 0:
            return f"rank(ts_mean({signal}, {window}))"
        if template == 1:
            return f"rank(ts_delta({signal}, {window}))"
        if template == 2:
            return f"rank(ts_zscore({signal}, {window}))"
        return f"-rank(ts_mean({signal}, {window}))"

    def _signature(self, expression: str) -> str:
        return self._NUMBER.sub("N", expression)
