from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class BrainSimulationConfig:
    region: str
    universe: str
    delay: int
    decay: int = 0
    neutralization: str = "INDUSTRY"
    truncation: float = 0.08
    pasteurization: Literal["ON", "OFF"] = "ON"
    test_period: str = "P0Y0M0D"
    unit_handling: str = "VERIFY"
    nan_handling: Literal["ON", "OFF"] = "OFF"
    max_trade: Literal["ON", "OFF"] = "OFF"
    visualization: bool = False
    simulation_mode: Literal["FULL", "QUICK"] | None = None

    def __post_init__(self) -> None:
        if not self.region.strip() or not self.universe.strip():
            raise ValueError("region and universe must not be empty")
        if self.delay not in (0, 1):
            raise ValueError("delay must be 0 or 1")
        if self.decay < 0:
            raise ValueError("decay must be non-negative")
        if not 0 <= self.truncation <= 1:
            raise ValueError("truncation must be between 0 and 1")


class AlphaPayloadFactory:
    """Create validated simulation payloads; transport/auth stays in a separate adapter."""

    @staticmethod
    def regular(expression: str, config: BrainSimulationConfig) -> dict:
        if not expression.strip():
            raise ValueError("regular expression must not be empty")
        return {
            "type": "REGULAR",
            "settings": AlphaPayloadFactory._settings(config),
            "regular": expression,
        }

    @staticmethod
    def super_alpha(
        selection: str,
        combo: str,
        config: BrainSimulationConfig,
        *,
        selection_handling: str = "POSITIVE",
        selection_limit: int = 100,
    ) -> dict:
        if not selection.strip() or not combo.strip():
            raise ValueError("selection and combo must not be empty")
        if selection_limit < 10:
            raise ValueError("selection_limit must be at least 10")
        return {
            "type": "SUPER",
            "settings": {
                **AlphaPayloadFactory._settings(config),
                "selectionHandling": selection_handling,
                "selectionLimit": selection_limit,
            },
            "selection": selection,
            "combo": combo,
        }

    @staticmethod
    def _settings(config: BrainSimulationConfig) -> dict:
        settings = {
            "instrumentType": "EQUITY",
            "region": config.region.upper(),
            "universe": config.universe,
            "delay": config.delay,
            "decay": config.decay,
            "neutralization": config.neutralization,
            "truncation": config.truncation,
            "pasteurization": config.pasteurization,
            "testPeriod": config.test_period,
            "unitHandling": config.unit_handling,
            "nanHandling": config.nan_handling,
            "maxTrade": config.max_trade,
            "language": "FASTEXPR",
            "visualization": config.visualization,
        }
        if config.simulation_mode is not None:
            mode = config.simulation_mode.upper()
            if mode not in {"FULL", "QUICK"}:
                raise ValueError("simulation_mode must be FULL or QUICK")
            settings["simulationMode"] = mode
            if mode == "QUICK":
                settings["visualization"] = False
        return settings
