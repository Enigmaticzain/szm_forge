"""
Seed the in-memory KnowledgeGraph from data/knowledge/*.json (shared with C++ backend).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

from knowledge_graph import EntityType, KnowledgeGraph, RelationType

logger = logging.getLogger(__name__)

DOMAIN_ENTITY_TYPE: Dict[str, EntityType] = {
    "materials": EntityType.MATERIAL,
    "equations": EntityType.EQUATION,
    "manufacturing": EntityType.PROCESS,
    "machine_elements": EntityType.MACHINE_ELEMENT,
    "machine_types": EntityType.SYSTEM,
    "robotics": EntityType.SYSTEM,
    "control_systems": EntityType.SYSTEM,
    "treatments": EntityType.TREATMENT,
    "standards": EntityType.STANDARD,
    "cad_cam": EntityType.SYSTEM,
}


def _resolve_kb_dir() -> Optional[Path]:
    candidates = [
        Path(__file__).resolve().parents[1] / "data" / "knowledge",
        Path.cwd() / "data" / "knowledge",
        Path.cwd().parent / "data" / "knowledge",
    ]
    for path in candidates:
        if path.is_dir():
            return path
    return None


def seed_knowledge_graph(kg: KnowledgeGraph) -> int:
    """Ingest all JSON domain files into the knowledge graph. Returns entity count added."""
    kb_dir = _resolve_kb_dir()
    if kb_dir is None:
        logger.warning("data/knowledge not found — skipping KB seed")
        return 0

    index_path = kb_dir / "index.json"
    domain_files: Dict[str, Path] = {}

    if index_path.is_file():
        index = json.loads(index_path.read_text(encoding="utf-8"))
        for d in index.get("domains", []):
            domain_id = d.get("id")
            file_name = d.get("file")
            if domain_id and file_name:
                domain_files[domain_id] = kb_dir / file_name
    else:
        for json_file in kb_dir.glob("*.json"):
            if json_file.name == "index.json":
                continue
            domain_files[json_file.stem] = json_file

    added = 0
    for domain_id, path in domain_files.items():
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            logger.error("Failed to parse %s: %s", path, exc)
            continue

        entity_type = DOMAIN_ENTITY_TYPE.get(domain_id, EntityType.PROPERTY)
        entries = data.get("entries", [])
        if not isinstance(entries, list):
            continue

        for entry in entries:
            if not isinstance(entry, dict) or "id" not in entry:
                continue
            name = entry.get("name", entry["id"])
            description = entry.get("notes") or entry.get("expression") or entry.get("category") or domain_id
            props = {k: v for k, v in entry.items() if k not in ("id", "name")}
            kg.add_entity(
                name=str(name),
                entity_type=entity_type,
                description=str(description)[:500],
                properties=props,
                source=f"data/knowledge/{path.name}",
                entity_id=f"kb_{domain_id}_{entry['id']}",
                metadata={"domain": domain_id, "kb_id": entry["id"]},
            )
            added += 1

    logger.info("Seeded %d KB entities from %s", added, kb_dir)
    return added


# ---------------------------------------------------------------------------
# Relationship seeding — derive edges between entities from the KB data
# itself, using explicit auditable rules. Every edge carries a `reasoning`
# string explaining why it exists.
# ---------------------------------------------------------------------------

_TOKEN_STOP = {
    "what", "when", "which", "how", "does", "can", "could", "should", "would",
    "the", "and", "for", "from", "with", "into", "this", "that", "are", "was",
    "were", "has", "have", "may", "might", "must", "shall", "will", "about",
    "between", "under", "over", "through", "during", "also", "very", "more",
    "most", "such", "than", "then", "there", "their", "where", "while",
    "because", "although", "thus", "unit", "type", "name", "used", "using",
    "general", "specific", "common",
}

_METAL_HINTS = (
    "steel", "aluminum", "aluminium", "copper", "titanium", "nickel",
    "magnesium", "cobalt", "iron", "alloy", "bronze", "brass",
)
_WELD_NAMES = ("gmaaw", "gtaw", "weld", "mig", "tig")
_MACHINING_NAMES = ("cnc turning", "cnc milling", "drilling", "grinding", "mill", "turn", "lathe")
_TOLERANCE_STD = ("iso 286",)


def _tokens(text: str) -> set:
    import re

    return {
        t
        for t in re.split(r"[^a-z0-9]+", str(text).lower())
        if len(t) >= 4 and t not in _TOKEN_STOP
    }


def seed_relationships(kg: KnowledgeGraph) -> int:
    """Derive relationship edges among seeded entities. Returns edge count."""
    ents = list(kg.entities.values())
    by_domain: Dict[str, list] = {}
    for e in ents:
        by_domain.setdefault(str((e.metadata or {}).get("domain", "")), []).append(e)

    added = 0
    seen = set()

    def link(a, b, rtype, strength, reasoning):
        nonlocal added
        if a is None or b is None or a.id == b.id:
            return
        key = (rtype.value, *sorted((a.id, b.id)))
        if key in seen:
            return
        seen.add(key)
        kg.add_relationship(a.id, b.id, rtype, strength=strength, causal=False, reasoning=reasoning)
        added += 1

    materials = by_domain.get("materials", [])
    equations = by_domain.get("equations", [])
    processes = by_domain.get("manufacturing", [])
    standards = by_domain.get("standards", [])

    # 1) equations within the same mechanics domain are related
    dom_groups: Dict[str, list] = {}
    for e in equations:
        dom_groups.setdefault(str((e.properties or {}).get("domain", "")), []).append(e)
    for dom, group in dom_groups.items():
        if not dom:
            continue
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                link(a, b, RelationType.SIMILAR_TO, 0.5, f"same equation domain: {dom}")

    # 2) weldable materials -> welding processes
    weld_procs = [p for p in processes if any(w in p.name.lower() for w in _WELD_NAMES)]
    for m in materials:
        props = m.properties or {}
        hay = " ".join(
            [m.name.lower(), str(props.get("category", "")).lower(), " ".join(map(str, props.get("tags", [])))]
        )
        if "weld" in hay:
            for p in weld_procs:
                link(m, p, RelationType.INFLUENCES, 0.7, "weldable material — joined with welding process")

    # 3) machinable metals -> CNC processes
    cnc_procs = [p for p in processes if any(w in p.name.lower() for w in ("cnc turning", "cnc milling"))]
    for m in materials:
        props = m.properties or {}
        cat = str(props.get("category", "")).lower()
        tags = " ".join(map(str, props.get("tags", []))).lower()
        if any(h in cat or h in tags or h in m.name.lower() for h in _METAL_HINTS):
            for p in cnc_procs:
                link(m, p, RelationType.INFLUENCES, 0.6, "machinable metal — candidate for CNC process")

    # 4) machining processes conform to ISO 286 tolerances
    iso = [s for s in standards if any(t in s.name.lower() for t in _TOLERANCE_STD)]
    for p in processes:
        if any(w in p.name.lower() for w in _MACHINING_NAMES):
            for s in iso:
                link(p, s, RelationType.CONFORMS_TO_STANDARD, 0.8,
                     "dimensional tolerances & fits govern machining operations")

    # 5) generic cross-domain token overlap on names (cached, capped)
    tokenized = [(e, _tokens(e.name), str((e.metadata or {}).get("domain", ""))) for e in ents]
    for i, (a, ta, da) in enumerate(tokenized):
        if not ta:
            continue
        for b, tb, db in tokenized[i + 1:]:
            if da == db or not tb:
                continue
            shared = ta & tb
            if shared:
                link(a, b, RelationType.SIMILAR_TO, 0.5, "shared term(s): " + ", ".join(sorted(shared)))
                if added >= 400:
                    return added
    return added
