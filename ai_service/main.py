#!/usr/bin/env python3
"""
SZM Forge AI Service
Python backend for agentic reasoning, knowledge graphs, and design optimization
Integrates: Knowledge Graphs, Causal Reasoning, Training Loops, Data Ingestion
"""

import os
import sys
from typing import Any, Dict, List, Optional, Tuple
import json
import logging
from fastapi import FastAPI, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import numpy as np

# Import AI modules
from knowledge_graph import KnowledgeGraph, Node, Edge, NodeType, RelationType
from causal_reasoning import CausalReasoningEngine, ReasoningMode
from training_loop import TrainingLoop, TrainingObjective, LearningPhase, SimulationResult
from data_ingestion import DataIngestionPipeline, SourceType, PatentCrawler, AcademicCrawler
from agentic_system import Agent, Tool, ToolType, Memory
from neo4j_client import Neo4jKnowledgeGraph
from simulation_integration import SimulationEngine, SimulationInputs, SolverType, SimulationOutputs
from batch_simulator import AutonomousBatchSimulator
from manufacturing_pipeline import ManufacturabilityValidator, GCodeExporter, CNCToolpathGenerator
from design_workflow import resolve_step_artifact, run_design_workflow
from material_synthesis import MaterialSynthesisEngine
from benchmarking import AIBenchmarker
from sandbox import EvolutionSandbox
from auth.auth_routes import router as auth_router
from chemistry_endpoints import router as chemistry_router
from mechanical_endpoints import router as mechanical_router
from electrical_endpoints import router as electrical_router
from materials_db import router as materials_db_router
from ai.llm_provider import (
    generate as llm_generate,
    provider_status as llm_provider_status,
    ProviderConfig as LLMProviderConfig,
    ProviderKind as LLMProviderKind,
    get_active_config as llm_get_active_config,
    load_config_file as llm_load_config_file,
    save_config_file as llm_save_config_file,
    mask_secret as llm_mask_secret,
    CONFIG_PATH as LLM_CONFIG_PATH,
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _jsonable(value: Any) -> Any:
    """Recursively coerce numpy scalars/arrays into plain JSON-serializable types."""
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    return value

# ============================================================
# Data Models for API Requests
# ============================================================

# ======================== WebSocket Event Model ========================
class ForgeEvent(BaseModel):
    event_type: str
    payload: dict


class MaterialProperties(BaseModel):
    """Material properties for AI model"""
    name: str
    density: float
    youngs_modulus: float
    poissons_ratio: float
    yield_strength: float
    ultimate_strength: float
    thermal_conductivity: float
    specific_heat: float
    thermal_expansion: float

class DesignOptimizationRequest(BaseModel):
    """Request for design optimization"""
    component_id: int
    optimization_type: str  # "weight", "cost", "strength"
    constraints: Dict[str, float]
    bounds: Dict[str, Tuple[float, float]]
    material_id: Optional[int] = None

class FailurePredictionRequest(BaseModel):
    """Request for failure prediction"""
    component_id: int
    load_cases: List[Dict[str, float]]
    environment: Dict[str, float]
    material_id: int
    confidence_level: float = 0.95

class MaterialEstimationRequest(BaseModel):
    """Request for material property estimation"""
    unknown_properties: List[str]
    known_properties: Dict[str, float]
    material_category: str  # "metal", "composite", "polymer", etc

class MaterialSynthesisRequest(BaseModel):
    """Request to synthesize a viable manufacturing material from chemistry inputs"""
    name: str = "Synthesized Material"
    family: str = "alloy"
    target_application: str = "general manufacturing"
    manufacturing_process: str = "CNC machining"
    constituents: List[Dict[str, Any]] = Field(default_factory=list)

# New models for AI reasoning system
class ReasoningRequest(BaseModel):
    """Request for reasoning about a design problem"""
    problem: str
    reasoning_mode: str = "forward_chain"  # forward_chain, backward_chain, counterfactual
    context: Optional[Dict[str, str]] = None

class DesignProblemRequest(BaseModel):
    """Request to solve a design problem"""
    problem_description: str
    objectives: List[TrainingObjective] = [TrainingObjective.DESIGN_VALIDITY]
    constraints: Optional[Dict[str, float]] = None

class KnowledgeGraphQueryRequest(BaseModel):
    """Query knowledge graph"""
    query_type: str  # "node", "path", "similar", "relations"
    target: str
    filters: Optional[Dict[str, str]] = None

class DataIngestionRequest(BaseModel):
    """Request to ingest data sources"""
    source_type: str  # patent, paper, standard, datasheet, etc.
    title: str
    content: str
    metadata: Dict[str, str] = {}

class BatchSimulationRequest(BaseModel):
    """Request to run headless batch simulations"""
    num_variations: int = 20

class DFMValidationRequest(BaseModel):
    """Request for DFM validation"""
    component_name: str
    parameters: Dict[str, float]
    process: str = "CNC"

class GCodeExportRequest(BaseModel):
    """Request to export G-Code"""
    component_name: str
    bounds: Dict[str, float]

class CNCToolpathRequest(BaseModel):
    """Request to generate a CNC milling toolpath"""
    component_name: str
    bounds: Dict[str, float]
    operation: str = "pocket"
    tool_diameter_mm: float = 10.0
    stepover_mm: Optional[float] = None
    stepdown_mm: float = 2.0
    feed_rate_mm_min: float = 1200.0
    plunge_rate_mm_min: float = 300.0
    spindle_speed_rpm: int = 8000
    safe_z_mm: float = 15.0

class DesignWorkflowRequest(BaseModel):
    """Request a prompt-driven CAD design with preliminary analysis."""
    prompt: str = Field(..., min_length=1, max_length=500)
    include_toolpath_preview: bool = False

class GraphRAGRequest(BaseModel):
    """Request for GraphRAG query against Neo4j"""
    query: str

# ============================================================
# Integrated AI Service (SZM Forge Core)
# ============================================================

class SZMForgeAIService:
    """
    Comprehensive AI service for autonomous engineering design.
    
    Integrates:
    - Knowledge Graph (ontologies, design patterns)
    - Causal Reasoning Engine (inference, hypothesis testing)
    - Training Loop (learning from simulation feedback)
    - Data Ingestion (patents, papers, standards)
    - Agent System (planning, tool orchestration)
    """
    
    def __init__(self):
        logger.info("Initializing SZM Forge AI Service...")
        
        # Initialize core components
        self.knowledge_graph = KnowledgeGraph(name="SZM_Legendary_KG")
        self.neo4j_graph = Neo4jKnowledgeGraph()  # Connects to Neo4j database or falls back to mock
        self.reasoning_engine = CausalReasoningEngine(self.knowledge_graph)
        self.data_pipeline = DataIngestionPipeline(self.knowledge_graph)
        self.simulation_engine = SimulationEngine()
        self.batch_simulator = AutonomousBatchSimulator(self.simulation_engine, self.knowledge_graph, max_workers=8)
        self.active_training_status = "Idle"
        
        def run_sim(design_str: str, thickness: float):
            self.active_training_status = f"Testing {design_str} against C++ SimulationEngine"
            inputs = SimulationInputs(
                component_name="AI_Generated_Part",
                geometry_file="",
                material="Steel",
                material_properties={"materialId": "MAT-STEEL-STRUCT"},
                loads={"loadKg": 500.0}, # Force failure on first try
                boundary_conditions={},
                parameters={"thickness": thickness}
            )
            out = self.simulation_engine.run_structural_analysis(inputs, solver=SolverType.SZM_CPP_ENGINE)
            return [SimulationResult(
                design_id="ai_design",
                simulation_type="structural",
                parameters={"thickness": thickness},
                outputs={"max_stress": out.max_stress},
                passed_checks=(out.min_safety_factor >= 1.0),
                margin_of_safety=out.min_safety_factor,
                confidence=0.95
            )]
            
        self.training_loop = TrainingLoop(
            knowledge_graph=self.knowledge_graph,
            reasoning_engine=self.reasoning_engine,
            agent=None,
            simulator=run_sim,
            learning_rate=0.01
        )
        
        self.evolution_sandbox = EvolutionSandbox(self.training_loop)
        
        # Initialize crawlers
        self.patent_crawler = PatentCrawler()
        self.academic_crawler = AcademicCrawler()
        
        # Initialize knowledge base with core rules
        self._initialize_core_knowledge()
        self._initialize_core_rules()

        try:
            from kb_seed import seed_knowledge_graph, seed_relationships
            seed_knowledge_graph(self.knowledge_graph)
            n_rel = seed_relationships(self.knowledge_graph)
            logger.info("Derived %d KB relationship edges", n_rel)
        except Exception as exc:
            logger.warning("KB seed skipped: %s", exc)
        
        logger.info("SZM Forge AI Service initialized successfully")
        
    def _initialize_core_knowledge(self):
        """Populate knowledge graph with foundational engineering knowledge"""
        logger.info("Initializing core knowledge graph...")
        
        # Add materials
        materials = [
            {"name": "Titanium", "properties": {"density": 4.5, "strength": 900}},
            {"name": "Aluminum", "properties": {"density": 2.7, "strength": 300}},
            {"name": "Steel", "properties": {"density": 7.85, "strength": 400}},
        ]
        
        for mat in materials:
            node = Node(
                id=f"mat_{mat['name'].lower()}",
                name=mat['name'],
                node_type=NodeType.MATERIAL,
                properties=mat['properties'],
                source="Engineering Handbook"
            )
            self.knowledge_graph.add_node(node)
        
        logger.info(f"Added {len(materials)} material nodes to KG")
    
    def _initialize_core_rules(self):
        """Initialize basic causal rules for reasoning"""
        logger.info("Initializing causal rules...")
        
        # Basic physics rules
        self.reasoning_engine.add_rule(
            antecedent="high_load",
            consequent="material_stress",
            reasoning="High loads cause increased stress in materials",
            confidence=0.95
        )
        
        self.reasoning_engine.add_rule(
            antecedent="material_stress",
            consequent="yield_risk",
            reasoning="Material stress above yield strength causes permanent deformation",
            confidence=0.92
        )
        
        self.reasoning_engine.add_rule(
            antecedent="high_temperature",
            consequent="thermal_expansion",
            reasoning="Temperature increase causes materials to expand",
            confidence=0.98
        )
        
        logger.info("Core causal rules initialized")
    
    # =============== Knowledge Graph Operations ===============
    
    def query_knowledge_graph(self, query_type: str, target: str, filters: Optional[Dict] = None) -> Dict:
        """
        Query the knowledge graph.
        
        Query types:
        - "node": Get node details
        - "path": Find causal path between concepts
        - "similar": Find similar components
        - "relations": Get related entities
        """
        try:
            if query_type == "node":
                node = self.knowledge_graph.query_node(target)
                if node:
                    return {"found": True, "node": node.to_dict()}
                return {"found": False, "message": f"Node {target} not found"}
            
            elif query_type == "path":
                # Find causal path from source to target
                # (simplified - would need source specified in filters)
                return {"path": [], "message": "Causal path query requires source node"}
            
            elif query_type == "similar":
                similar = self.knowledge_graph.find_similar_components(target)
                return {"similar_to": target, "matches": similar}
            
            elif query_type == "relations":
                node = self.knowledge_graph.query_node(target)
                if not node:
                    return {"found": False}
                
                outgoing = self.knowledge_graph.get_outgoing_edges(target)
                incoming = self.knowledge_graph.get_incoming_edges(target)
                
                return {
                    "node": target,
                    "outgoing_relations": len(outgoing),
                    "incoming_relations": len(incoming)
                }
            
            else:
                return {"error": f"Unknown query type: {query_type}"}
        
        except Exception as e:
            logger.error(f"KG query error: {e}")
            return {"error": str(e)}
    
    # =============== Reasoning Operations ===============
    
    def reason_about_problem(self, problem: str, mode: str = "forward_chain") -> Dict:
        """
        Apply causal reasoning to understand a design problem.
        
        Reasoning modes:
        - "forward_chain": Given facts, derive conclusions
        - "backward_chain": Given goal, find prerequisites
        - "counterfactual": What-if scenario analysis
        """
        try:
            if mode == "forward_chain":
                # Extract facts from problem and forward chain
                facts = {"high_load", "structural_analysis"}  # Placeholder
                derived = self.reasoning_engine.forward_chain(facts)
                return {
                    "mode": mode,
                    "derived_facts": derived,
                    "count": len(derived)
                }
            
            elif mode == "backward_chain":
                # Find path to goal
                chain = self.reasoning_engine.backward_chain(problem)
                if chain:
                    return {
                        "goal": problem,
                        "chain": self.reasoning_engine.export_reasoning_chain(chain),
                        "confidence": chain.confidence
                    }
                return {"goal": problem, "found": False, "message": "No reasoning path found"}
            
            elif mode == "counterfactual":
                # Counterfactual: "If X were different, what would happen?"
                reasoning = self.reasoning_engine.counterfactual_reasoning(problem, "material", "aluminum")
                return {"counterfactual": reasoning}
            
            else:
                return {"error": f"Unknown reasoning mode: {mode}"}
        
        except Exception as e:
            logger.error(f"Reasoning error: {e}")
            return {"error": str(e)}
    
    # =============== Design Problem Solving ===============
    
    def solve_design_problem(self, problem: str, objectives: List[str]) -> Dict:
        """
        Solve a design problem using the training loop.
        """
        try:
            self.active_training_status = f"Starting autonomous problem solving: {problem}"
            obj = TrainingObjective[objectives[0].upper()] if objectives else TrainingObjective.DESIGN_VALIDITY
            
            # Run training episode (this will autonomously loop)
            episode = self.training_loop.run_episode(problem, objective=obj)
            self.active_training_status = f"Idle (Last episode {'succeeded' if episode.success else 'failed'})"
            
            return {
                "episode_id": episode.episode_id,
                "problem": problem,
                "success": bool(episode.success),
                "reward": float(episode.reward),
                "reasoning": episode.reasoning_trace.to_dict() if episode.reasoning_trace else None,
                "duration_seconds": episode.duration_seconds
            }
        
        except Exception as e:
            logger.error(f"Design problem solving error: {e}")
            return {"error": str(e)}
    
    # =============== Batch Simulation ===============
    
    def run_batch_simulation(self, num_variations: int, background_tasks: BackgroundTasks) -> Dict:
        """Trigger autonomous batch learning"""
        if self.batch_simulator.is_running:
            return {"status": "error", "message": "Batch simulator is already running"}
            
        background_tasks.add_task(self.batch_simulator.run_headless_batch, num_variations)
        return {"status": "started", "message": f"Dispatched {num_variations} variations to background thread pool"}

    # =============== Data Ingestion ===============
    
    def ingest_data(self, source_type: str, title: str, content: str, metadata: Dict) -> Dict:
        """
        Ingest new knowledge from various sources.
        Supported sources: patent, paper, standard, datasheet, failure_analysis
        """
        try:
            # Resolve by enum VALUE first ('paper'), then by NAME ('TECHNICAL_PAPER')
            try:
                source = SourceType(str(source_type).strip().lower())
            except ValueError:
                try:
                    source = SourceType[str(source_type).strip().upper()]
                except KeyError:
                    return {
                        "error": f"Unsupported source_type '{source_type}'. "
                        f"Valid types: {[t.value for t in SourceType]}"
                    }
            
            if source == SourceType.PATENT:
                doc = self.data_pipeline.ingest_patent(
                    title=title,
                    url=metadata.get("url", ""),
                    patent_id=metadata.get("patent_id", "unknown"),
                    abstract=metadata.get("abstract", ""),
                    content=content,
                    inventors=metadata.get("inventors", []),
                    publication_date=metadata.get("pub_date", ""),
                    claims=metadata.get("claims", [])
                )
            
            elif source == SourceType.TECHNICAL_PAPER:
                doc = self.data_pipeline.ingest_paper(
                    title=title,
                    url=metadata.get("url", ""),
                    arxiv_id=metadata.get("arxiv_id"),
                    authors=metadata.get("authors", []),
                    abstract=content[:500],  # Summary
                    content=content,
                    journal=metadata.get("journal", "")
                )
            
            elif source == SourceType.STANDARD:
                doc = self.data_pipeline.ingest_standard(
                    title=title,
                    standard_id=metadata.get("standard_id", "unknown"),
                    content=content,
                    organization=metadata.get("organization", "ISO"),
                    scope=metadata.get("scope", "")
                )
            
            elif source == SourceType.DATASHEET:
                doc = self.data_pipeline.ingest_datasheet(
                    component_name=metadata.get("component", ""),
                    manufacturer=metadata.get("manufacturer", ""),
                    content=content,
                    properties=metadata.get("properties", {}),
                    specifications=metadata.get("specs", {})
                )
            
            elif source == SourceType.FAILURE_ANALYSIS:
                doc = self.data_pipeline.ingest_failure_analysis(
                    incident_id=metadata.get("incident_id", "unknown"),
                    title=title,
                    description=content,
                    root_cause=metadata.get("root_cause", ""),
                    component_failed=metadata.get("component", ""),
                    failure_mode=metadata.get("failure_mode", ""),
                    mitigation=metadata.get("mitigation", ""),
                    source=metadata.get("source", "unknown")
                )
            
            else:
                return {"error": f"Unsupported source type: {source_type}"}
            
            # Process the document
            self.data_pipeline.process_document(doc)
            
            return {
                "status": "success",
                "document_id": doc.id,
                "source_type": source_type,
                "entities_extracted": len(doc.extracted_entities),
                "relations_extracted": len(doc.extracted_relations)
            }
        
        except Exception as e:
            logger.error(f"Data ingestion error: {e}")
            return {"error": str(e)}
    
    def get_corpus_stats(self) -> Dict:
        """Get statistics about ingested corpus"""
        return self.data_pipeline.get_corpus_stats()
    
    # =============== Training and Learning ===============
    
    def get_training_report(self) -> Dict:
        """Get comprehensive training report"""
        return self.training_loop.get_training_report()
    
    def export_training_data(self, filepath: str = "/tmp/training_data.json"):
        """Export training data for analysis"""
        self.training_loop.export_training_data(filepath)
        return {"status": "exported", "filepath": filepath}
    
    # =============== System Status ===============
    
    def get_system_status(self) -> Dict:
        """Get overall system status"""
        kg_stats = self.knowledge_graph.get_stats()
        corpus_stats = self.data_pipeline.get_corpus_stats()
        training_stats = self.training_loop.get_training_report()
        
        return {
            "service": "SZM Forge AI",
            "version": "2.0.0",
            "status": "operational",
            "knowledge_graph": kg_stats,
            "corpus": corpus_stats,
            "training": {
                "phase": self.training_loop.phase.value,
                "episodes": training_stats["total_episodes"],
                "success_rate": training_stats["success_rate"],
                "active_status": self.active_training_status,
                "batch_status": self.batch_simulator.active_batch_status
            }
        }

# Legacy AIService (kept for backward compatibility)
class AIModelUnavailableError(RuntimeError):
    """Raised when a legacy prediction capability has no validated model."""


class AIService:
    """Compatibility holder for legacy routes with no validated model backends."""
    
    def __init__(self):
        self.models = {}
        self.scaler = None
        logger.info("Initializing Legacy AIService...")
        self._load_models()
        
    def _load_models(self):
        """No validated legacy checkpoints are currently configured."""
        logger.info("Legacy prediction models unavailable: no validated checkpoints configured")
        
    def estimate_material_properties(self, request: MaterialEstimationRequest) -> Dict:
        """Report unavailable until a trained and validated model is configured."""
        raise AIModelUnavailableError(
            "Material-property estimation is unavailable: no trained and validated model is loaded."
        )
    
    def predict_failure(self, request: FailurePredictionRequest) -> Dict:
        """Report unavailable until a trained and validated model is configured."""
        raise AIModelUnavailableError(
            "Failure prediction is unavailable: no trained and validated model is loaded."
        )
    
    def optimize_design(self, request: DesignOptimizationRequest) -> Dict:
        """Report unavailable until a validated optimizer is connected to this API."""
        raise AIModelUnavailableError(
            "Design optimization is unavailable: no validated optimizer is connected to this endpoint."
        )

# ============================================================
# FastAPI Application
# ============================================================

app = FastAPI(
    title="SZM Forge AI Service",
    version="2.0.0",
    description="Agentic AI backend for autonomous engineering design with knowledge graphs and reasoning"
)

# ---------------------------------------------------------------------------
# Local-service boundary (see docs/security/LOCAL_SERVICE_SECURITY.md)
#
# The AI service runs on the developer's machine. A wildcard CORS policy would
# let any web page the user visits call these privileged local endpoints, so the
# default allowlist contains only the local SZM UI origins. Deployments that
# really need a different front end must opt in explicitly with
# SZM_AI_CORS_ORIGINS (comma separated) or the single value "*" for a container
# that is not reachable from the internet.
# ---------------------------------------------------------------------------
_DEFAULT_UI_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    # Packaged desktop app UI origin (served on :8000); see cad_service.
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
]


def resolve_cors_origins(raw: str | None = None) -> list[str]:
    """Return the effective CORS allowlist (wildcard requires explicit opt-in)."""
    value = (raw if raw is not None else os.environ.get("SZM_AI_CORS_ORIGINS", "")).strip()
    if value == "*":
        return ["*"]
    origins = [item.strip() for item in value.split(",") if item.strip()]
    return origins or list(_DEFAULT_UI_ORIGINS)


_ALLOWED_ORIGINS = resolve_cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOWED_ORIGINS,
    # Credentials are only meaningful (and only safe) with an explicit origin list.
    allow_credentials="*" not in _ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)

app.include_router(auth_router)
app.include_router(chemistry_router)
app.include_router(mechanical_router)
app.include_router(electrical_router)
app.include_router(materials_db_router)

# Mount the engineering-stack router (step import, crawlers, reports, …).
# These were previously defined but never registered, so the endpoints 404'd.
try:
    from routes.engine_routes import register_engine_routes
    register_engine_routes(app)
except Exception as exc:  # pragma: no cover — startup must not die on router import issues
    logger.warning("Engine routes not mounted: %s", exc)

# Mount the Virtual Workshop router (catalogue, acceptance-test evaluation,
# session persistence). Optional: the browser engine works without it.
try:
    from virtual_workshop import router as virtual_workshop_router
    app.include_router(virtual_workshop_router)
except Exception as exc:  # pragma: no cover — startup must not die on router import issues
    logger.warning("Virtual workshop routes not mounted: %s", exc)

# Mount the asset registry router (local catalogue query, import preview and
# staging receipts). Optional: offline scene import works without it.
try:
    from assets.routes import register_asset_routes
    register_asset_routes(app)
except Exception as exc:  # pragma: no cover — startup must not die on router import issues
    logger.warning("Asset registry routes not mounted: %s", exc)

# Initialize services
szm_ai = SZMForgeAIService()  # New integrated AI service
legacy_ai = AIService()  # Legacy service for backward compatibility



# ======================== WebSocket Endpoint ========================
from fastapi import WebSocket
from typing import List

active_connections: List[WebSocket] = []

@app.websocket("/ws/events")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_connections.append(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Parse event
            try:
                event = ForgeEvent.parse_raw(data)
                logger.info(f"Received event: {event.event_type} | Payload: {event.payload}")
                if event.event_type == "screen_action":
                    await websocket.send_text(json.dumps({"response": "Action received", "echo": event.payload}))
                else:
                    await websocket.send_text(json.dumps({"response": "Event received", "type": event.event_type}))
            except Exception as e:
                logger.error(f"WebSocket event error: {e}")
                try:
                    await websocket.send_text(json.dumps({"error": str(e)}))
                except Exception:
                    break
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
    except Exception as e:
        logger.warning(f"WebSocket closed with error: {e}")
    finally:
        if websocket in active_connections:
            active_connections.remove(websocket)

# ======================== Health & Status ========================

@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "healthy", "service": "SZM_Forge_AI_v2"}

@app.get("/api/status")
async def system_status():
    """Get comprehensive system status"""
    return szm_ai.get_system_status()

# ======================== Knowledge Graph Endpoints ========================

@app.post("/api/kg/query")
async def kg_query(request: KnowledgeGraphQueryRequest):
    """Query the knowledge graph"""
    result = szm_ai.query_knowledge_graph(
        query_type=request.query_type,
        target=request.target,
        filters=request.filters
    )
    return result

@app.get("/api/kg/stats")
async def kg_stats():
    """Get knowledge graph statistics"""
    stats = szm_ai.knowledge_graph.get_stats()
    return stats


@app.get("/api/kg/graph")
async def kg_graph(limit: int = 400):
    """Nodes + relationship edges of the seeded ontology, for graph visualization."""
    kg = szm_ai.knowledge_graph
    nodes = [
        {
            "id": e.id,
            "name": e.name,
            "type": e.entity_type.value,
            "description": (e.description or "")[:160],
        }
        for e in kg.entities.values()
    ]
    edges = [
        {
            "source": r.source_id,
            "target": r.target_id,
            "type": r.relation_type.value,
            "reasoning": (r.reasoning or "")[:160],
        }
        for r in list(kg.relationships.values())[:limit]
    ]
    return {"nodes": nodes, "edges": edges}

# ======================== GraphRAG Endpoints ========================

@app.post("/api/graphrag/query")
async def graphrag_query(request: GraphRAGRequest):
    """Query the knowledge base using GraphRAG, optionally synthesised by an LLM.

    Grounding order: the seeded SZM ontology (in-memory KnowledgeGraph with
    derived relationship edges) is searched first; the legacy Neo4j/mock
    lookup remains as fallback.
    """
    # --- 1) grounded search over the seeded ontology ---
    local_hits: List[Dict[str, Any]] = []
    try:
        local_hits = szm_ai.knowledge_graph.search_entities(request.query, limit=8)
    except Exception as exc:  # noqa: BLE001
        logger.warning("local KG search failed: %s", exc)

    if local_hits:
        lines = [
            f"SZM ontology — {len(local_hits)} matched entit"
            f"{'y' if len(local_hits) == 1 else 'ies'} for \"{request.query}\":"
        ]
        context: List[Dict[str, Any]] = []
        key_props = (
            "yieldStrength_MPa", "ultimateStrength_MPa", "youngsModulus_GPa",
            "density_kg_m3", "expression", "domain", "category", "grade",
            "process", "parameters", "examples", "tags", "Sp_MPa", "Su_MPa",
        )
        for ent in local_hits:
            props = ent.get("properties") or {}
            bits = [f"{k}={props[k]}" for k in key_props if k in props][:4]
            lines.append(f"• {ent['name']} [{ent.get('type')}] — {ent.get('description', '')}"[:240])
            if bits:
                lines.append("    " + ", ".join(bits))
            for r in (ent.get("relations") or [])[:3]:
                lines.append(f"    {r}"[:240])
            context.append({
                "id": ent.get("id"),
                "name": ent.get("name"),
                "type": ent.get("type"),
                "properties": props,
                "relations": ent.get("relations") or [],
                "score": ent.get("score"),
            })
        grounded_answer = "\n".join(lines)

        # --- 2) optional LLM synthesis on top of the grounded context ---
        llm_result = llm_generate(query=request.query, graphrag_context=grounded_answer)
        if llm_result.generated:
            return {
                "query": request.query,
                "answer": llm_result.text,
                "context": context,
                "confidence": 0.88,
                "matchedTerms": [llm_result.provider, llm_result.model] + [e["name"] for e in local_hits[:3]],
                "llm_provider": llm_result.provider,
                "llm_generated": True,
                "grounding": "seeded-ontology+llm",
            }
        return {
            "query": request.query,
            "answer": grounded_answer,
            "context": context,
            "confidence": 0.9,
            "matchedTerms": [e["name"] for e in local_hits[:5]],
            "llm_provider": llm_result.provider,
            "llm_generated": False,
            "grounding": "seeded-ontology",
        }

    # --- 3) fallback: legacy Neo4j/mock lookup ---
    try:
        result = szm_ai.neo4j_graph.graph_rag_lookup(request.query)

        # Build the GraphRAG-only answer (original behaviour)
        graphrag_answer = f"{result['insight']}\n\n"
        if result['context']:
            graphrag_answer += "Context from Knowledge Graph:\n"
            for item in result['context']:
                graphrag_answer += f"- {item}\n"

        matched_terms = (
            ["GraphRAG", "Neo4j"]
            + [
                str(k)
                for item in result['context']
                for k in item.keys()
                if k in ('name', 'type')
            ][:3]
        )

        # --- LLM synthesis (new) ---
        llm_result = llm_generate(
            query=request.query,
            graphrag_context=graphrag_answer,
        )

        if llm_result.generated:
            answer = llm_result.text
            confidence = 0.88
            matched_terms = [llm_result.provider, llm_result.model] + matched_terms
        else:
            answer = graphrag_answer
            confidence = 0.92

        return {
            "query": request.query,
            "answer": answer,
            "context": result['context'],
            "confidence": confidence,
            "matchedTerms": matched_terms,
            "llm_provider": llm_result.provider,
            "llm_generated": llm_result.generated,
        }
    except Exception as e:
        logger.error(f"Error querying GraphRAG: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/llm/status")
async def llm_status():
    """Report which LLM provider is configured and whether it is ready."""
    return llm_provider_status()


class LLMConfigRequest(BaseModel):
    provider: str = Field(..., description="none | ollama | openai_compatible | szm_adapter")
    ollama_url: str = ""
    ollama_model: str = ""
    openai_base_url: str = ""
    openai_model: str = ""
    openai_api_key: str = Field(
        default="",
        description="Leave empty to keep the currently stored key; send a value to replace it",
    )
    max_new_tokens: int = Field(default=256, ge=16, le=4096)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)


@app.get("/api/llm/config")
async def llm_config_get():
    """Current effective config (API key masked) + the persisted file contents."""
    config = llm_get_active_config()
    stored = llm_load_config_file()
    return {
        "effective": {
            "provider": config.kind.value,
            "ollama_url": config.ollama_url,
            "ollama_model": config.ollama_model,
            "openai_base_url": config.openai_base_url,
            "openai_model": config.openai_model,
            "openai_api_key_set": bool(config.openai_api_key),
            "openai_api_key_masked": llm_mask_secret(config.openai_api_key),
            "max_new_tokens": config.max_new_tokens,
            "temperature": config.temperature,
        },
        "stored": {k: v for k, v in stored.items() if k != "openai_api_key"},
        "stored_has_api_key": bool(stored.get("openai_api_key")),
        "config_path": str(LLM_CONFIG_PATH),
        "providers": [k.value for k in LLMProviderKind],
    }


@app.post("/api/llm/config")
async def llm_config_set(request: LLMConfigRequest):
    """Persist provider config (hot-reloaded — no restart) and report status."""
    try:
        kind = LLMProviderKind(request.provider.strip().lower())
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown provider '{request.provider}'. "
            f"Valid: {[k.value for k in LLMProviderKind]}",
        )

    stored = llm_load_config_file()
    payload = {
        "provider": kind.value,
        "ollama_url": request.ollama_url.strip(),
        "ollama_model": request.ollama_model.strip(),
        "openai_base_url": request.openai_base_url.strip(),
        "openai_model": request.openai_model.strip(),
        "max_new_tokens": request.max_new_tokens,
        "temperature": request.temperature,
    }
    # Only overwrite the stored key when a new one is supplied.
    if request.openai_api_key.strip():
        payload["openai_api_key"] = request.openai_api_key.strip()
    elif stored.get("openai_api_key"):
        payload["openai_api_key"] = stored["openai_api_key"]

    llm_save_config_file(payload)
    return {
        "status": "saved",
        "config": payload | {"openai_api_key": llm_mask_secret(payload.get("openai_api_key", ""))},
        "llm_status": llm_provider_status(),
    }


# ======================== Reasoning Endpoints ========================

@app.post("/api/reason")
async def reason(request: ReasoningRequest):
    """Apply causal reasoning to a problem"""
    result = szm_ai.reason_about_problem(request.problem, request.reasoning_mode)
    return result

# ======================== Design Problem Solving ========================

@app.post("/api/solve-design-problem")
async def solve_design_problem(request: DesignProblemRequest, background_tasks: BackgroundTasks):
    """Solve a design problem using agentic reasoning"""
    result = szm_ai.solve_design_problem(
        problem=request.problem_description,
        objectives=[obj.value for obj in request.objectives]
    )
    return _jsonable(result)

# ======================== Batch Learning Endpoints ========================

@app.post("/api/batch-simulate")
async def batch_simulate(request: BatchSimulationRequest, background_tasks: BackgroundTasks):
    """Run headless batch parameter sweeps to teach the AI"""
    return szm_ai.run_batch_simulation(request.num_variations, background_tasks)

# ======================== Manufacturing Endpoints ========================

@app.post("/api/workflow/design-to-manufacture")
async def design_to_manufacture(request: DesignWorkflowRequest):
    """Create a parametric design and return preliminary analysis/manufacturing stages."""
    prompt = request.prompt.strip()
    if not prompt:
        raise HTTPException(status_code=422, detail="A non-empty part description is required.")
    return run_design_workflow(
        prompt,
        include_toolpath_preview=request.include_toolpath_preview,
    )

@app.get("/api/workflow/design/{design_id}/step")
async def download_design_step(design_id: str):
    """Download a generated STEP artifact by its workflow ID."""
    artifact = resolve_step_artifact(design_id)
    if artifact is None:
        raise HTTPException(status_code=404, detail="STEP artifact not found.")
    return FileResponse(
        artifact,
        filename=f"{artifact.parent.name}.step",
        media_type="application/octet-stream",
    )

@app.post("/api/manufacturability/validate")
async def validate_dfm(request: DFMValidationRequest):
    """Validate component for manufacturability"""
    return ManufacturabilityValidator.validate_design(request.component_name, request.parameters, request.process)

@app.post("/api/manufacturability/export-gcode")
async def export_gcode(request: GCodeExportRequest):
    """Export robotic tool paths for manufacturing"""
    gcode = GCodeExporter.export_gcode(request.component_name, request.bounds)
    return {"gcode": gcode}

@app.post("/api/manufacturability/cnc-toolpath")
async def generate_cnc_toolpath(request: CNCToolpathRequest):
    """Generate CNC milling G-code and preview path metadata"""
    return CNCToolpathGenerator.generate_rectangular_milling_job(
        component_name=request.component_name,
        bounds=request.bounds,
        operation=request.operation,
        tool_diameter_mm=request.tool_diameter_mm,
        stepover_mm=request.stepover_mm,
        stepdown_mm=request.stepdown_mm,
        feed_rate_mm_min=request.feed_rate_mm_min,
        plunge_rate_mm_min=request.plunge_rate_mm_min,
        spindle_speed_rpm=request.spindle_speed_rpm,
        safe_z_mm=request.safe_z_mm,
    )

# ======================== Machine Learning Pipeline Endpoints ========================
def _default_ml_data_dir() -> str:
    """Repo machine_data/ directory, independent of the process cwd."""
    from pathlib import Path as _Path
    repo_data = _Path(__file__).resolve().parent.parent / "machine_data"
    return str(repo_data) if repo_data.is_dir() else "./machine_data"


try:
    from machine_learning_training import MachineLearningPipeline
    ml_pipeline = MachineLearningPipeline(_default_ml_data_dir())
except ImportError as e:
    logger.warning(f"Could not import MachineLearningPipeline: {e}")
    ml_pipeline = None

class MLGenerateRequest(BaseModel):
    machine_type: str = "cnc_mill"
    # Plan 5 alias: clients may send {"type": ..., "parameters": {...}}
    type: Optional[str] = None
    count: int = 1
    parameters: Optional[Dict[str, Any]] = None

@app.post("/api/ml/ingest")
async def ml_ingest():
    """Ingest machine data"""
    if not ml_pipeline:
        raise HTTPException(status_code=503, detail="ML Pipeline not initialized")
    count = ml_pipeline.ingest_data()
    return {"status": "success", "count": count}

@app.post("/api/ml/learn")
async def ml_learn():
    """Learn patterns from ingested data"""
    if not ml_pipeline:
        raise HTTPException(status_code=503, detail="ML Pipeline not initialized")
    count = ml_pipeline.learn_patterns()
    return {"status": "success", "patterns_learned": count}

@app.post("/api/ml/generate")
async def ml_generate(req: MLGenerateRequest):
    """Generate C++ code for new machines"""
    if not ml_pipeline:
        raise HTTPException(status_code=503, detail="ML Pipeline not initialized")
    machine_type = req.type or req.machine_type
    machines = ml_pipeline.generate_machines(machine_type, req.count, req.parameters)
    results = []
    for m in machines:
        code = ml_pipeline.generate_code(m)
        results.append({
            "id": m.id,
            "name": m.name,
            "machine_type": m.machine_type,
            "confidence": m.confidence_score,
            "specification": m.specification,
            "header": code.get("header_content", ""),
            "source": code.get("source_content", ""),
            "cmake": code.get("cmake_snippet", "")
        })
    return {"status": "success", "generated": results}

# Plan 5 endpoints (same pipeline, plan-shaped paths/bodies)
class AITrainRequest(BaseModel):
    data_dir: Optional[str] = None

class AIGenerateRequest(BaseModel):
    machine_type: str = "cnc_mill"
    type: Optional[str] = None
    count: int = 1
    parameters: Optional[Dict[str, Any]] = None
    capabilities: Optional[List[str]] = None

@app.post("/ai/train")
async def ai_train(req: Optional[AITrainRequest] = None):
    """Ingest machine_data and learn patterns (Plan 5: POST /ai/train)."""
    if not ml_pipeline:
        raise HTTPException(status_code=503, detail="ML Pipeline not initialized")
    if req and req.data_dir:
        from pathlib import Path as _Path
        ml_pipeline.data_dir = _Path(req.data_dir)
    count = ml_pipeline.ingest_data()
    if count == 0:
        raise HTTPException(status_code=400, detail="No machine data found")
    pattern_count = ml_pipeline.learn_patterns()
    return {"status": "success", "machines_ingested": count, "count": count,
            "patterns_learned": pattern_count}

@app.post("/ai/generate")
async def ai_generate(req: AIGenerateRequest):
    """Generate a machine definition from type+parameters (Plan 5: POST /ai/generate)."""
    if not ml_pipeline:
        raise HTTPException(status_code=503, detail="ML Pipeline not initialized")
    machine_type = req.type or req.machine_type
    machines = ml_pipeline.generate_machines(machine_type, req.count, req.parameters)
    if not machines:
        raise HTTPException(status_code=400, detail="Failed to generate machine")
    generated = [{
        "id": m.id,
        "name": m.name,
        "machine_type": m.machine_type,
        "confidence": m.confidence_score,
        "specification": m.specification,
    } for m in machines]
    return {"status": "success", "machine_type": machine_type,
            "specification": machines[0].specification,
            "confidence": machines[0].confidence_score,
            "generated": generated}

# ======================== Evolution Endpoints ========================

@app.post("/api/evolution/benchmark")
async def run_benchmark():
    """Run an AI performance benchmark"""
    return AIBenchmarker.run_benchmark(szm_ai.training_loop, num_runs=3)

@app.post("/api/evolution/mutate")
async def run_mutation():
    """Run a sandbox parameter mutation"""
    return szm_ai.evolution_sandbox.mutate_parameters()

# ======================== Data Ingestion Endpoints ========================

@app.post("/api/ingest-data")
async def ingest_data(request: DataIngestionRequest):
    """Ingest new knowledge from various sources"""
    result = szm_ai.ingest_data(
        source_type=request.source_type,
        title=request.title,
        content=request.content,
        metadata=request.metadata
    )
    if isinstance(result, dict) and result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])
    return result

@app.get("/api/corpus/stats")
async def corpus_stats():
    """Get corpus statistics"""
    return szm_ai.get_corpus_stats()

# ======================== Training & Learning Endpoints ========================

@app.get("/api/training/report")
async def training_report():
    """Get comprehensive training report"""
    return szm_ai.get_training_report()

@app.post("/api/training/export")
async def export_training(filepath: str = "/tmp/training_data.json"):
    """Export training data for analysis"""
    return szm_ai.export_training_data(filepath)

# ======================== Legacy Endpoints (backward compatibility) ========================

@app.post("/api/materials/synthesize")
async def synthesize_material(request: MaterialSynthesisRequest):
    """Synthesize a manufacturing-ready material candidate from chemistry inputs"""
    try:
        return MaterialSynthesisEngine.synthesize({
            "name": request.name,
            "family": request.family,
            "target_application": request.target_application,
            "manufacturing_process": request.manufacturing_process,
            "constituents": request.constituents,
        })
    except Exception as e:
        logger.error(f"Error synthesizing material: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/estimate-materials")
async def estimate_materials(request: MaterialEstimationRequest):
    """Estimate unknown material properties from known ones"""
    try:
        result = legacy_ai.estimate_material_properties(request)
        return result
    except AIModelUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Error estimating materials: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/predict-failure")
async def predict_failure(request: FailurePredictionRequest):
    """Predict component failure probability and modes"""
    try:
        result = legacy_ai.predict_failure(request)
        return result
    except AIModelUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Error predicting failure: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/optimize-design")
async def optimize_design(request: DesignOptimizationRequest, background_tasks: BackgroundTasks):
    """Optimize component design (async)"""
    try:
        result = legacy_ai.optimize_design(request)
        return result
    except AIModelUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Error optimizing design: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/models")
async def list_models():
    """List available AI models"""
    return {
        "models": {
            "material_estimator": "Unavailable: no trained and validated model is loaded",
            "failure_predictor": "Unavailable: no trained and validated model is loaded",
            "design_optimizer": "Unavailable: no validated optimizer is connected to the legacy endpoint",
            "knowledge_graph": "Implementation present; runtime validation status not reported",
            "causal_reasoner": "Implementation present; runtime validation status not reported",
            "agentic_system": "Implementation present; runtime validation status not reported"
        },
        "ai_service": "SZM Forge AI v2.0"
    }

if __name__ == "__main__":
    import uvicorn

    # Bind loopback by default; containers set SZM_AI_HOST=0.0.0.0 explicitly.
    _host = os.environ.get("SZM_AI_HOST", "127.0.0.1")
    _port = int(os.environ.get("SZM_AI_PORT", "8001"))
    uvicorn.run(app, host=_host, port=_port)
