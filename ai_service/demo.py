#!/usr/bin/env python3
"""Deterministic SZM Forge demo with explicit unavailable AI capabilities.

This is not an AI inference or engineering-validation demo. It records caller-
supplied knowledge, shows that an unconfidence-scored rule chain remains
unknown-confidence, and reports the disabled training loop honestly.
"""

import logging

from knowledge_graph import KnowledgeGraph, EntityType, RelationType
from causal_reasoning import CausalReasoningEngine

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def demo_knowledge_graph() -> KnowledgeGraph:
    """Record two caller-supplied entities without assigning confidence."""
    graph = KnowledgeGraph(name="Deterministic_Demo_KG")
    bearing = graph.add_entity(
        name="Rolling Bearing",
        entity_type=EntityType.COMPONENT,
        description="Caller-supplied demonstration component",
        properties={"type": "ball_bearing"},
        source="explicit demo input",
    )
    shaft = graph.add_entity(
        name="Steel Shaft",
        entity_type=EntityType.COMPONENT,
        description="Caller-supplied demonstration component",
        properties={"material": "steel"},
        source="explicit demo input",
    )
    graph.add_relationship(
        source_id=bearing.id,
        target_id=shaft.id,
        relation_type=RelationType.SUPPORTS_FUNCTION,
        reasoning="Relationship supplied explicitly by this demo caller",
        evidence=["explicit demo input"],
    )
    print(f"Recorded {len(graph.entities)} entities and {len(graph.relationships)} relationship.")
    print("Entity/relationship confidence and strength: unavailable unless explicitly supplied.")
    return graph


def demo_reasoning(graph: KnowledgeGraph) -> CausalReasoningEngine:
    """Show a rule chain without turning it into an AI confidence claim."""
    engine = CausalReasoningEngine(graph)
    engine.add_rule(
        antecedent="load_applied",
        consequent="stress_observed",
        reasoning="Explicit demonstration rule; no confidence was supplied",
    )
    chain = engine.backward_chain("stress_observed")
    if chain is not None:
        print(f"Rule steps recorded: {len(chain.steps)}")
        print(f"Chain confidence: {chain.confidence if chain.confidence is not None else 'unavailable'}")
    print("No AI recommendation or engineering certification was generated.")
    return engine


def demo_training_unavailable(graph: KnowledgeGraph, reasoner: CausalReasoningEngine):
    """Inspect the training boundary without requiring optional ML packages."""
    try:
        from training_loop import TrainingLoop
    except ImportError as exc:
        print("Training status: unavailable")
        print(f"Training dependencies are not installed: {exc}")
        return None

    training = TrainingLoop(
        knowledge_graph=graph,
        reasoning_engine=reasoner,
        agent=None,
    )
    report = training.get_training_report()
    print(f"Training status: {report['status']}")
    print(report["error"])
    return training


def main() -> int:
    print("SZM Forge deterministic demo — no AI inference or training")
    try:
        graph = demo_knowledge_graph()
        reasoner = demo_reasoning(graph)
        demo_training_unavailable(graph, reasoner)
    except Exception as exc:  # pragma: no cover - command-line diagnostic
        logger.error("Demo failed: %s", exc, exc_info=True)
        return 1
    print("Demo completed without AI inference, training, or engineering certification.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
