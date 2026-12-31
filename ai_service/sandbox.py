import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


EVOLUTION_UNAVAILABLE_DETAIL = (
    "AI evolution is unavailable: no validated reasoning provider or "
    "project-specific simulator is configured."
)


class EvolutionUnavailableError(RuntimeError):
    """Raised when random mutation/adoption would be presented as AI learning."""


class EvolutionSandbox:
    """Fail-closed boundary for the legacy autonomous evolution sandbox."""

    def __init__(self, training_loop):
        self.training_loop = training_loop
        self.current_params: Dict[str, Any] = {}
        self.best_score = None

    def mutate_parameters(self) -> Dict[str, Any]:
        """Do not randomly mutate parameters or invent a benchmark result."""
        raise EvolutionUnavailableError(EVOLUTION_UNAVAILABLE_DETAIL)
