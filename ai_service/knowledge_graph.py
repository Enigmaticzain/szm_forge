"""
Knowledge Graph and Ontology System for SZM Forge

This module implements the foundation for a domain knowledge graph that captures:
- Engineering components and their relationships
- Material properties and constraints
- Failure modes and mitigation strategies
- Design rationale and causal connections
"""

from typing import Dict, List, Optional, Set, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
import json
import logging
from datetime import datetime
import uuid

logger = logging.getLogger(__name__)


class EntityType(Enum):
    """Ontology entity types"""
    COMPONENT = "component"
    MATERIAL = "material"
    FUNCTION = "function"
    CONSTRAINT = "constraint"
    FAILURE_MODE = "failure_mode"
    DESIGN_PRINCIPLE = "design_principle"
    STANDARD = "standard"
    PROPERTY = "property"
    SYSTEM = "system"
    PROCESS = "process"
    MACHINE_ELEMENT = "machine_element"
    EQUATION = "equation"
    TREATMENT = "treatment"


class RelationType(Enum):
    """Relationship types in the knowledge graph"""
    COMPOSED_OF = "composed_of"
    SUPPORTS_FUNCTION = "supports_function"
    SUBJECT_TO_CONSTRAINT = "subject_to_constraint"
    CAUSES_FAILURE = "causes_failure"
    MITIGATES = "mitigates"
    IMPLEMENTS_PRINCIPLE = "implements_principle"
    CONFORMS_TO_STANDARD = "conforms_to_standard"
    HAS_PROPERTY = "has_property"
    SIMILAR_TO = "similar_to"
    DERIVED_FROM = "derived_from"
    INFLUENCES = "influences"
    ENABLES = "enables"


@dataclass
class Entity:
    """Core ontology entity"""
    id: str
    name: str
    entity_type: EntityType
    description: str
    properties: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    source: Optional[str] = None  # Paper, patent, standard, etc.
    confidence: Optional[float] = None  # Explicit evidence confidence; null when unknown
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.entity_type.value,
            "description": self.description,
            "properties": self.properties,
            "metadata": self.metadata,
            "source": self.source,
            "confidence": self.confidence
        }


@dataclass
class Relationship:
    """Relationship between entities with causal semantics"""
    id: str
    source_id: str
    target_id: str
    relation_type: RelationType
    strength: Optional[float] = None  # Explicit relationship weight; null when unknown
    causal: bool = False  # Is this a causal relationship?
    reasoning: str = ""  # Why does this relationship exist?
    evidence: List[str] = field(default_factory=list)  # References
    bidirectional: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "source": self.source_id,
            "target": self.target_id,
            "type": self.relation_type.value,
            "strength": self.strength,
            "causal": self.causal,
            "reasoning": self.reasoning,
            "evidence": self.evidence
        }


class KnowledgeGraph:
    """
    Ontology-driven knowledge graph for engineering domain.
    
    Stores and retrieves engineering knowledge including:
    - Components, materials, functions
    - Constraints and failure modes
    - Causal relationships
    - Design rationales
    """
    
    def __init__(self, name: str = "SZM_Forge_KG"):
        self.name = name
        self.entities: Dict[str, Entity] = {}
        self.relationships: Dict[str, Relationship] = {}
        self.entity_index: Dict[str, Set[str]] = {}  # type -> set of entity_ids
        self.logger = logger
        
    def add_entity(
        self,
        name: str,
        entity_type: EntityType,
        description: str,
        properties: Optional[Dict[str, Any]] = None,
        source: Optional[str] = None,
        confidence: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
        entity_id: Optional[str] = None,
    ) -> Entity:
        """Add entity to knowledge graph"""
        if entity_id and entity_id in self.entities:
            return self.entities[entity_id]

        resolved_id = entity_id or str(uuid.uuid4())
        
        entity = Entity(
            id=resolved_id,
            name=name,
            entity_type=entity_type,
            description=description,
            properties=properties or {},
            source=source,
            confidence=confidence,
            metadata=metadata or {}
        )
        
        self.entities[resolved_id] = entity
        
        # Index by type
        if entity_type not in self.entity_index:
            self.entity_index[entity_type] = set()
        self.entity_index[entity_type].add(resolved_id)
        
        self.logger.info(f"Added entity: {name} ({entity_type.value})")
        return entity
    
    def add_relationship(
        self,
        source_id: str,
        target_id: str,
        relation_type: RelationType,
        strength: Optional[float] = None,
        causal: bool = False,
        reasoning: str = "",
        evidence: Optional[List[str]] = None,
        bidirectional: bool = False,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Relationship:
        """Add relationship between entities"""
        rel_id = str(uuid.uuid4())
        
        relationship = Relationship(
            id=rel_id,
            source_id=source_id,
            target_id=target_id,
            relation_type=relation_type,
            strength=strength,
            causal=causal,
            reasoning=reasoning,
            evidence=evidence or [],
            bidirectional=bidirectional,
            metadata=metadata or {}
        )
        
        self.relationships[rel_id] = relationship
        
        if bidirectional and source_id != target_id:
            reverse_rel_id = str(uuid.uuid4())
            reverse_rel = Relationship(
                id=reverse_rel_id,
                source_id=target_id,
                target_id=source_id,
                relation_type=relation_type,
                strength=strength,
                causal=causal,
                reasoning=reasoning,
                evidence=evidence or [],
                bidirectional=False,
                metadata=metadata or {}
            )
            self.relationships[reverse_rel_id] = reverse_rel
        
        self.logger.info(
            f"Added relationship: {source_id} --{relation_type.value}--> {target_id}"
        )
        return relationship
    
    def get_entity(self, entity_id: str) -> Optional[Entity]:
        """Retrieve entity by ID"""
        return self.entities.get(entity_id)
    
    def find_entity(self, name: str) -> Optional[Entity]:
        """Find entity by name"""
        for entity in self.entities.values():
            if entity.name.lower() == name.lower():
                return entity
        return None
    
    def get_entities_by_type(self, entity_type: EntityType) -> List[Entity]:
        """Get all entities of a specific type"""
        entity_ids = self.entity_index.get(entity_type, set())
        return [self.entities[eid] for eid in entity_ids]
    
    def get_neighbors(
        self,
        entity_id: str,
        relation_types: Optional[List[RelationType]] = None,
        depth: int = 1
    ) -> Dict[str, List[Entity]]:
        """
        Get neighboring entities (graph traversal).
        Returns dict mapping relation_type -> list of neighboring entities
        """
        neighbors = {}
        visited = {entity_id}
        
        def traverse(current_id: str, current_depth: int):
            if current_depth >= depth:
                return
            
            for rel in self.relationships.values():
                # Check outgoing relationships
                if rel.source_id == current_id:
                    if relation_types is None or rel.relation_type in relation_types:
                        target_entity = self.entities.get(rel.target_id)
                        if target_entity and rel.target_id not in visited:
                            rel_type = rel.relation_type.value
                            if rel_type not in neighbors:
                                neighbors[rel_type] = []
                            neighbors[rel_type].append(target_entity)
                            visited.add(rel.target_id)
                            traverse(rel.target_id, current_depth + 1)
        
        traverse(entity_id, 0)
        return neighbors
    
    def find_causal_paths(
        self,
        source_id: str,
        target_id: str,
        max_depth: int = 5
    ) -> List[List[Entity]]:
        """
        Find causal paths between entities.
        Returns list of paths (each path is list of entities)
        """
        paths = []
        
        def dfs(current_id: str, target: str, path: List[str], visited: Set[str]):
            if current_id == target:
                paths.append([self.entities[eid] for eid in path])
                return
            
            if len(path) >= max_depth or current_id in visited:
                return
            
            visited.add(current_id)
            
            for rel in self.relationships.values():
                if rel.source_id == current_id and rel.causal:
                    next_id = rel.target_id
                    if next_id not in visited:
                        dfs(next_id, target, path + [next_id], visited.copy())
        
        dfs(source_id, target_id, [source_id], set())
        return paths
    
    def query_by_properties(
        self,
        entity_type: EntityType,
        properties: Dict[str, Any]
    ) -> List[Entity]:
        """Query entities by type and properties"""
        results = []
        for entity in self.get_entities_by_type(entity_type):
            matches = all(
                entity.properties.get(k) == v
                for k, v in properties.items()
            )
            if matches:
                results.append(entity)
        return results
    
    def export_to_json(self, filepath: str):
        """Export knowledge graph to JSON"""
        export_data = {
            "name": self.name,
            "entities": [e.to_dict() for e in self.entities.values()],
            "relationships": [r.to_dict() for r in self.relationships.values()],
            "exported_at": datetime.now().isoformat()
        }
        
        with open(filepath, 'w') as f:
            json.dump(export_data, f, indent=2)
        
        self.logger.info(f"Knowledge graph exported to {filepath}")
    
    def import_from_json(self, filepath: str):
        """Import knowledge graph from JSON"""
        with open(filepath, 'r') as f:
            data = json.load(f)
        
        # Reconstruct entities
        for entity_data in data.get("entities", []):
            entity = Entity(
                id=entity_data["id"],
                name=entity_data["name"],
                entity_type=EntityType(entity_data["type"]),
                description=entity_data["description"],
                properties=entity_data.get("properties", {}),
                source=entity_data.get("source"),
                confidence=entity_data.get("confidence"),
                metadata=entity_data.get("metadata", {})
            )
            self.entities[entity.id] = entity
            
            # Index
            if entity.entity_type not in self.entity_index:
                self.entity_index[entity.entity_type] = set()
            self.entity_index[entity.entity_type].add(entity.id)
        
        # Reconstruct relationships
        for rel_data in data.get("relationships", []):
            rel = Relationship(
                id=rel_data["id"],
                source_id=rel_data["source"],
                target_id=rel_data["target"],
                relation_type=RelationType(rel_data["type"]),
                strength=rel_data.get("strength"),
                causal=rel_data.get("causal", False),
                reasoning=rel_data.get("reasoning", ""),
                evidence=rel_data.get("evidence", [])
            )
            self.relationships[rel.id] = rel
        
        self.logger.info(f"Knowledge graph imported from {filepath}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get knowledge graph statistics"""
        entity_counts = {etype.value: len(eids) for etype, eids in self.entity_index.items()}
        relation_counts = {}
        
        for rel in self.relationships.values():
            rtype = rel.relation_type.value
            relation_counts[rtype] = relation_counts.get(rtype, 0) + 1
        
        return {
            "total_entities": len(self.entities),
            "entity_counts": entity_counts,
            "total_relationships": len(self.relationships),
            "relationship_counts": relation_counts,
            "causal_relationships": sum(
                1 for r in self.relationships.values() if r.causal
            )
        }


# ---------------------------------------------------------------------------
# Legacy compatibility layer — main.py (and older callers) use the Node/Edge
# API. Rather than rewriting those call sites, adapt them onto the current
# Entity/Relationship/KnowledgeGraph API here.
# ---------------------------------------------------------------------------

def Node(
    id: Optional[str] = None,
    name: str = "",
    node_type=None,
    properties: Optional[Dict[str, Any]] = None,
    source: Optional[str] = None,
    description: str = "",
    confidence: Optional[float] = None,
    metadata: Optional[Dict[str, Any]] = None,
    **_ignored,
) -> "Entity":
    """Legacy factory: Node(node_type=...) -> Entity(entity_type=...)."""
    if isinstance(node_type, EntityType):
        et = node_type
    elif node_type:
        try:
            et = EntityType[str(node_type).upper()]
        except KeyError:
            et = EntityType.COMPONENT
    else:
        et = EntityType.COMPONENT
    return Entity(
        id=id or name,
        name=name,
        entity_type=et,
        description=description,
        properties=dict(properties or {}),
        metadata=dict(metadata or {}),
        source=source,
        confidence=confidence,
    )


Edge = Relationship
NodeType = EntityType


def _add_node(self, node: Entity) -> Entity:
    """Legacy alias for add_entity that accepts a Node/Entity instance."""
    if isinstance(node, Entity):
        return self.add_entity(
            name=node.name,
            entity_type=node.entity_type,
            description=node.description,
            properties=node.properties,
            source=node.source,
            confidence=node.confidence,
            metadata=node.metadata,
            entity_id=node.id,
        )
    raise TypeError("add_node expects an Entity/Node instance")


def _query_node(self, key: str) -> Optional[Entity]:
    """Legacy lookup: by id first, then by name."""
    return self.get_entity(key) or self.find_entity(key)


def _get_outgoing_edges(self, entity_id: str) -> List[Relationship]:
    return [r for r in self.relationships.values() if r.source_id == entity_id]


def _get_incoming_edges(self, entity_id: str) -> List[Relationship]:
    return [r for r in self.relationships.values() if r.target_id == entity_id]


def _find_similar_components(self, name: str, limit: int = 5) -> List[Entity]:
    """Naive token-overlap similarity across entities (good enough for AI context)."""
    needle = str(name).lower()
    scored = []
    for e in self.entities.values():
        hay = f"{e.name} {e.description}".lower()
        score = sum(1 for tok in needle.split() if tok and tok in hay)
        if score or needle in hay:
            scored.append((score, e))
    scored.sort(key=lambda x: -x[0])
    return [e for _, e in scored[:limit]]


def _get_stats(self) -> Dict[str, Any]:
    by_type: Dict[str, int] = {}
    for e in self.entities.values():
        by_type[e.entity_type.value] = by_type.get(e.entity_type.value, 0) + 1
    return {"nodes": len(self.entities), "edges": len(self.relationships), "node_types": by_type}


KnowledgeGraph.add_node = _add_node
KnowledgeGraph.query_node = _query_node
KnowledgeGraph.get_outgoing_edges = _get_outgoing_edges
KnowledgeGraph.get_incoming_edges = _get_incoming_edges
KnowledgeGraph.find_similar_components = _find_similar_components
KnowledgeGraph.get_stats = _get_stats


_SEARCH_STOP = {
    "what", "when", "which", "how", "does", "can", "could", "should", "would",
    "the", "and", "for", "from", "with", "into", "this", "that", "are", "was",
    "were", "you", "your", "my", "me", "please", "tell", "explain", "about",
    "best", "good", "use", "using", "used", "work", "works", "working",
}


def _search_entities(self, query: str, limit: int = 8) -> List[Dict[str, Any]]:
    """Token-overlap search across the seeded ontology, with 1-hop relations."""
    import re

    toks = [
        t
        for t in re.split(r"[^a-z0-9]+", str(query).lower())
        if len(t) >= 3 and t not in _SEARCH_STOP
    ]
    if not toks:
        return []
    scored: List[Tuple[float, Entity]] = []
    for e in self.entities.values():
        name_l = e.name.lower()
        desc_l = (e.description or "").lower()
        prop_l = " ".join(str(v).lower() for v in (e.properties or {}).values())
        score = 0.0
        for t in toks:
            if t in name_l:
                score += 3.0 if t in name_l.split() else 2.0
            if t in desc_l:
                score += 1.0
            if t in prop_l:
                score += 0.5
        if score > 0:
            scored.append((score, e))
    scored.sort(key=lambda x: (-x[0], x[1].name))
    out: List[Dict[str, Any]] = []
    for score, e in scored[:limit]:
        d = e.to_dict()
        d["score"] = round(score, 2)
        rels: List[str] = []
        for r in self.get_outgoing_edges(e.id)[:4]:
            t = self.get_entity(r.target_id)
            why = f" ({r.reasoning})" if r.reasoning else ""
            rels.append(f"— {r.relation_type.value} → {t.name if t else r.target_id}{why}")
        for r in self.get_incoming_edges(e.id)[:3]:
            s = self.get_entity(r.source_id)
            rels.append(f"← {s.name if s else r.source_id} — {r.relation_type.value} →")
        d["relations"] = rels
        out.append(d)
    return out


KnowledgeGraph.search_entities = _search_entities
