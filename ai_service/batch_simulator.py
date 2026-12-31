"""Fail-closed boundary for autonomous batch learning.

Random parameter variations and graph entities labelled "proven safe" are not
simulation evidence. Explicit caller-supplied simulation records remain
possible in the engineering services, but this legacy autonomous loop is not a
validated training provider.
"""

from typing import Dict, List

from simulation_integration import SimulationEngine, SimulationInputs
from knowledge_graph import KnowledgeGraph


BATCH_UNAVAILABLE_DETAIL = (
    "Autonomous batch learning is unavailable: no validated reasoning provider "
    "or project-specific simulator is configured."
)


class AutonomousBatchSimulator:
    """Retain the legacy constructor without executing an autonomous loop."""

    def __init__(self, simulation_engine: SimulationEngine, knowledge_graph: KnowledgeGraph, max_workers: int = 4):
        self.simulation_engine = simulation_engine
        self.kg = knowledge_graph
        self.max_workers = max_workers
        self.active_batch_status = BATCH_UNAVAILABLE_DETAIL
        self.is_running = False

    def generate_parameter_space(self, num_variations: int = 20) -> List[SimulationInputs]:
        """Do not invent loads, geometry, or a failure envelope."""
        del num_variations
        self.active_batch_status = BATCH_UNAVAILABLE_DETAIL
        return []

    def process_feedback_loop(self, inputs: SimulationInputs, max_stress: float, margin_of_safety: float):
        """Do not turn unvalidated numbers into design principles or failures."""
        del inputs, max_stress, margin_of_safety
        self.active_batch_status = BATCH_UNAVAILABLE_DETAIL
        return {
            "status": "unavailable",
            "error": BATCH_UNAVAILABLE_DETAIL,
            "confidence": None,
        }

    def run_headless_batch(self, num_variations: int = 20):
        """Refuse the legacy autonomous batch instead of running dummy work."""
        del num_variations
        self.is_running = False
        self.active_batch_status = BATCH_UNAVAILABLE_DETAIL
        return {
            "status": "unavailable",
            "error": BATCH_UNAVAILABLE_DETAIL,
            "completed": None,
            "successes": None,
            "failures": None,
            "confidence": None,
            "confidence_status": "unavailable — no validated batch result",
        }
