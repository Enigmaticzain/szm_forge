import logging
from typing import Dict, List, Any, Optional

try:
    from neo4j import GraphDatabase
    NEO4J_AVAILABLE = True
except ImportError:
    NEO4J_AVAILABLE = False

try:
    from falkordb import FalkorDB
    FALKORDB_AVAILABLE = True
except ImportError:
    FALKORDB_AVAILABLE = False

logger = logging.getLogger(__name__)


GRAPH_UNAVAILABLE_DETAIL = (
    "Knowledge graph service unavailable: no connected external graph; "
    "no AI answer was generated."
)


class Neo4jKnowledgeGraph:
    """Retrieve records from an external graph without inventing offline data.

    A disconnected client never returns a demonstration graph as project
    evidence. Connected queries return retrieval context only; they do not
    generate engineering recommendations or calibrated confidence scores.
    """

    def __init__(self, uri="bolt://localhost:7687", user="neo4j", password="password", use_falkordb: bool = False):
        self.driver = None
        self.falkor = None
        self.connected = False
        self.backend = "memory"

        if use_falkordb and FALKORDB_AVAILABLE:
            try:
                self.falkor = FalkorDB(host="localhost", port=6379)
                self.connected = True
                self.backend = "falkordb"
                logger.info("Connected to FalkorDB.")
            except Exception as exc:
                logger.warning("FalkorDB unavailable: %s", exc)

        if not self.connected and NEO4J_AVAILABLE:
            try:
                self.driver = GraphDatabase.driver(uri, auth=(user, password))
                self.driver.verify_connectivity()
                self.connected = True
                self.backend = "neo4j"
                logger.info("Successfully connected to Neo4j Knowledge Graph.")
                self._initialize_schema()
            except Exception as exc:
                logger.warning("Failed to connect to Neo4j: %s", exc)
                self.connected = False
                self.backend = "memory"
        elif not self.connected and not NEO4J_AVAILABLE:
            logger.warning("neo4j python package not installed; external graph is unavailable.")

    def close(self):
        if self.driver is not None:
            self.driver.close()
        self.driver = None
        self.connected = False
        self.backend = "memory"

    @staticmethod
    def _unavailable(detail: str = GRAPH_UNAVAILABLE_DETAIL) -> Dict[str, Any]:
        return {
            "status": "unavailable",
            "matched_nodes": 0,
            "context": [],
            "insight": detail,
            "error": detail,
        }

    @staticmethod
    def _retrieval_result(records: List[Dict[str, Any]], backend: str) -> Dict[str, Any]:
        return {
            "status": "success",
            "matched_nodes": len(records),
            "context": records,
            "insight": (
                f"Retrieved {len(records)} record(s) from {backend}. "
                "Retrieval context only; no engineering recommendation or calibrated confidence score was generated."
            ),
        }

    def _query_falkordb_graph(self, cypher: str) -> List[Dict[str, Any]]:
        if self.falkor is None:
            return []
        try:
            graph = self.falkor.select_graph("szm_engineering")
            res = graph.query(cypher)
            rows = getattr(res, "result_set", None) or []
            headers = [
                h[1] if isinstance(h, (list, tuple)) and len(h) > 1 else str(h)
                for h in (getattr(res, "header", None) or [])
            ]
            if headers:
                return [dict(zip(headers, row)) for row in rows]
            return [{"row": list(row)} for row in rows]
        except Exception as exc:
            logger.warning("FalkorDB query failed (%s); returning no retrieved records", exc)
            return []

    def _initialize_schema(self):
        """Create constraints and indexes for EngineeringNode."""
        if not self.connected or self.driver is None:
            return
        query = """
        CREATE CONSTRAINT engineering_node_id IF NOT EXISTS
        FOR (n:EngineeringNode) REQUIRE n.id IS UNIQUE
        """
        try:
            with self.driver.session() as session:
                session.run(query)
                logger.info("Neo4j schema initialized: EngineeringNode constraints created.")
        except Exception as exc:
            logger.error("Error initializing schema: %s", exc)

    def graph_rag_lookup(self, query_text: str) -> Dict[str, Any]:
        """Return external retrieval context, or an explicit unavailable result."""
        if not self.connected:
            return self._unavailable()

        query_text_lower = query_text.lower()
        if self.backend == "falkordb" and self.falkor is not None:
            if "stress" in query_text_lower and "joint" in query_text_lower:
                cypher = (
                    "MATCH (j:EngineeringNode:Joint)-[:CONNECTS]->(p:Part) "
                    "WHERE j.stress > 800 "
                    "RETURN j.name AS joint_name, j.stress AS stress, p.name AS connected_part LIMIT 5"
                )
            else:
                cypher = "MATCH (n:EngineeringNode) RETURN labels(n) AS labels, n.name AS name LIMIT 3"
            records = self._query_falkordb_graph(cypher)
            return self._retrieval_result(records, "FalkorDB")

        if self.backend == "neo4j" and self.driver is not None:
            try:
                if "stress" in query_text_lower and "joint" in query_text_lower:
                    cypher = """
                    MATCH (j:EngineeringNode:Joint)-[:CONNECTS]->(p:Part)
                    WHERE j.stress > 800
                    RETURN j.name as joint_name, j.stress as stress, p.name as connected_part
                    LIMIT 5
                    """
                else:
                    cypher = """
                    MATCH (n:EngineeringNode)
                    RETURN labels(n) as labels, n.name as name LIMIT 3
                    """
                with self.driver.session() as session:
                    result = session.run(cypher)
                    records = [dict(record) for record in result]
                return self._retrieval_result(records, "Neo4j")
            except Exception as exc:
                logger.error("Neo4j query failed: %s", exc)
                return self._unavailable("Knowledge graph query failed; no AI answer was generated.")

        return self._unavailable()
