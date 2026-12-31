"""
SZM Forge - Machine Learning Training Service
=============================================

This module ingests real machine JSON data for inspection. Heuristic
training, pattern learning, and machine/code generation are disabled until a
validated provider is configured.

Usage:
    python machine_learning_training.py --ingest ./machines_data/

Pattern learning and machine/code generation currently fail closed because no
validated provider is configured. Real JSON ingestion remains available.
"""

import sys
import json
import argparse
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
import logging

logger = logging.getLogger(__name__)


class AIProviderUnavailable(RuntimeError):
    """Raised when a heuristic AI/ML operation has no validated provider."""


ML_LEARN_UNAVAILABLE_DETAIL = (
    "ML pattern learning is unavailable: no validated training dataset or "
    "project-specific design provider is configured."
)
MACHINE_GENERATION_UNAVAILABLE_DETAIL = (
    "Machine generation is unavailable: no validated model or project-specific "
    "design provider is configured."
)


def _refuse_ml_operation(detail: str):
    raise AIProviderUnavailable(detail)

# Optional ML imports
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    print("Warning: NumPy not available; no ML fallback is enabled.")

try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    print("Warning: PyTorch not available; ML training remains unavailable.")

try:
    from datasets import Dataset, load_dataset
    HF_DATASETS_AVAILABLE = True
except ImportError:
    HF_DATASETS_AVAILABLE = False

try:
    from huggingface_hub import HfApi, create_repo
    HF_HUB_AVAILABLE = True
except ImportError:
    HF_HUB_AVAILABLE = False


# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass
class MachineParameter:
    name: str
    category: str
    unit: str = ""
    min_value: float = 0.0
    max_value: float = 100.0
    default_value: float = 50.0
    current_value: float = 50.0
    description: str = ""


@dataclass
class MachineComponent:
    id: str
    name: str
    component_type: str
    parameters: List[MachineParameter] = field(default_factory=list)
    compatible_with: List[str] = field(default_factory=list)
    metadata: Dict = field(default_factory=dict)


@dataclass
class MachineSpecification:
    id: str
    name: str
    manufacturer: str = ""
    model: str = ""
    machine_type: str = "generic"
    components: List[MachineComponent] = field(default_factory=list)
    capabilities: List[str] = field(default_factory=list)
    specifications: Dict[str, str] = field(default_factory=dict)
    source_file: str = ""
    tags: List[str] = field(default_factory=list)


@dataclass
class LearnedPattern:
    id: str
    pattern_type: str
    description: str
    machine_types: List[str] = field(default_factory=list)
    component_types: List[str] = field(default_factory=list)
    pattern_data: Dict[str, Any] = field(default_factory=dict)
    confidence: Optional[float] = None
    occurrence_count: int = 0
    examples: List[str] = field(default_factory=list)


@dataclass
class GeneratedMachine:
    id: str
    name: str
    machine_type: str
    specification: Dict
    confidence_score: Optional[float]
    generated_code_path: str = ""
    is_compiled: bool = False


# =============================================================================
# MACHINE DATA PARSER
# =============================================================================

class MachineDataParser:
    """
    Parses machine data from various formats:
    - JSON specification files
    - CSV parameter tables
    - STEP/IGES CAD files (unavailable without a validated geometry kernel)
    - Simulation result files
    """
    
    @staticmethod
    def parse_json_spec(filepath: str) -> Optional[MachineSpecification]:
        """Parse JSON machine specification."""
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
            
            spec = MachineSpecification(
                id=data.get('id', f'machine_{len(data)}'),
                name=data.get('name', 'Unknown Machine'),
                manufacturer=data.get('manufacturer', ''),
                model=data.get('model', ''),
                machine_type=data.get('type', 'generic'),
                source_file=filepath
            )
            
            # Parse components
            for comp_data in data.get('components', []):
                params = []
                for p_data in comp_data.get('parameters', []):
                    params.append(MachineParameter(
                        name=p_data.get('name', 'param'),
                        category=p_data.get('category', 'general'),
                        unit=p_data.get('unit', ''),
                        min_value=p_data.get('min', 0.0),
                        max_value=p_data.get('max', 100.0),
                        default_value=p_data.get('default', 50.0),
                        current_value=p_data.get('default', 50.0),
                        description=p_data.get('description', '')
                    ))
                
                spec.components.append(MachineComponent(
                    id=comp_data.get('id', f'comp_{len(spec.components)}'),
                    name=comp_data.get('name', 'Component'),
                    component_type=comp_data.get('type', 'generic'),
                    parameters=params,
                    compatible_with=comp_data.get('compatible_with', []),
                    metadata=comp_data.get('metadata', {})
                ))
            
            # Parse specifications
            spec.specifications = data.get('specifications', {})
            
            # Parse tags
            spec.tags = data.get('tags', [])
            
            # Parse capabilities
            spec.capabilities = data.get('capabilities', [])
            
            return spec
            
        except Exception as e:
            print(f"Error parsing {filepath}: {e}")
            return None
    
    @staticmethod
    def parse_csv_params(filepath: str) -> List[MachineParameter]:
        """Parse CSV parameter table."""
        params = []
        
        # Simple CSV parsing
        with open(filepath, 'r') as f:
            lines = f.readlines()
        
        if len(lines) < 2:
            return params
        
        headers = lines[0].strip().split(',')
        
        for line in lines[1:]:
            values = line.strip().split(',')
            if len(values) >= len(headers):
                param = MachineParameter(name=values[0])
                for i, header in enumerate(headers[1:], 1):
                    try:
                        value = float(values[i]) if i < len(values) else 0.0
                        if header == 'min':
                            param.min_value = value
                        elif header == 'max':
                            param.max_value = value
                        elif header == 'default':
                            param.default_value = value
                            param.current_value = value
                    except ValueError:
                        pass
                params.append(param)
        
        return params
    
    @staticmethod
    def parse_cad_file(filepath: str) -> Optional[Dict]:
        """Return no CAD result until a validated geometry kernel is configured.

        A fixed bounding box or empty feature list would be fabricated geometry,
        not a parsed STEP/IGES result.
        """
        return None


# =============================================================================
# PATTERN LEARNING ENGINE
# =============================================================================

class PatternLearningEngine:
    """Compatibility surface for learning, which is currently unavailable."""

    def __init__(self):
        self.patterns = []
        self.machines = []

    def learn_from_machines(self, machines: List[MachineSpecification]):
        _refuse_ml_operation(ML_LEARN_UNAVAILABLE_DETAIL)

    def learn_parameter_ranges(self):
        _refuse_ml_operation(ML_LEARN_UNAVAILABLE_DETAIL)

    def learn_structural_patterns(self):
        _refuse_ml_operation(ML_LEARN_UNAVAILABLE_DETAIL)

    def learn_component_relationships(self):
        _refuse_ml_operation(ML_LEARN_UNAVAILABLE_DETAIL)

    def learn_design_constraints(self):
        _refuse_ml_operation(ML_LEARN_UNAVAILABLE_DETAIL)

    def std_dev(self, values: List[float]) -> float:
        """Deterministic descriptive statistic; not a learned AI result."""
        if len(values) < 2:
            return 0.0
        mean = sum(values) / len(values)
        variance = sum((v - mean) ** 2 for v in values) / len(values)
        return variance ** 0.5


# =============================================================================
# MACHINE GENERATOR
# =============================================================================

class MachineGenerator:
    """Compatibility surface for machine generation, currently unavailable."""

    def __init__(self, patterns: List[LearnedPattern]):
        self.patterns = patterns

    @staticmethod
    def normalize_machine_type(machine_type: str) -> str:
        """Normalize a type label without generating a machine specification."""
        key = str(machine_type or 'generic').strip().lower().replace('-', '_').replace(' ', '_')
        aliases = {
            'cncmill': 'cnc_mill', 'mill': 'cnc_mill', 'milling_machine': 'cnc_mill',
            'robotarm': 'robot_arm', 'robotic_arm': 'robot_arm', 'arm': 'robot_arm',
            '3dprinter': 'printer_3d', 'printer': 'printer_3d', 'fdm_printer': 'printer_3d',
            'lathe': 'cnc_lathe',
        }
        return aliases.get(key.replace('_', ''), aliases.get(key, key))

    def generate_machine(
        self,
        machine_type: str,
        parameters: Dict[str, float],
        required_capabilities: List[str] = None
    ) -> GeneratedMachine:
        _refuse_ml_operation(MACHINE_GENERATION_UNAVAILABLE_DETAIL)

    def generate_variants(
        self,
        base_machine: MachineSpecification,
        count: int = 5,
        variation_factor: float = 0.2
    ) -> List[GeneratedMachine]:
        _refuse_ml_operation(MACHINE_GENERATION_UNAVAILABLE_DETAIL)


# =============================================================================
# CODE GENERATOR
# =============================================================================

class CodeGenerator:
    """Compatibility surface for source generation, currently unavailable."""

    def generate_machine_code(self, machine: GeneratedMachine) -> Dict[str, str]:
        _refuse_ml_operation(MACHINE_GENERATION_UNAVAILABLE_DETAIL)

    def generate_header(self, machine: GeneratedMachine, class_name: str) -> str:
        _refuse_ml_operation(MACHINE_GENERATION_UNAVAILABLE_DETAIL)

    def generate_source(self, machine: GeneratedMachine, class_name: str) -> str:
        _refuse_ml_operation(MACHINE_GENERATION_UNAVAILABLE_DETAIL)

    def generate_cmake(self, machine: GeneratedMachine, class_name: str) -> str:
        _refuse_ml_operation(MACHINE_GENERATION_UNAVAILABLE_DETAIL)

    @staticmethod
    def to_camel_case(name: str) -> str:
        return ''.join(word.capitalize() for word in name.replace('-', ' ').split())

    @staticmethod
    def to_pascal_case(name: str) -> str:
        return ''.join(word.capitalize() for word in name.replace('_', ' ').split())


# =============================================================================
# MAIN PIPELINE
# =============================================================================

class MachineLearningPipeline:
    """Real data ingestion and dataset utilities; AI/ML generation is disabled."""
    
    def __init__(self, data_dir: str = './machine_data'):
        self.data_dir = Path(data_dir)
        self.machines = []
        self.patterns = []
        self.pattern_engine = PatternLearningEngine()
        self.generator = None
        self.code_generator = CodeGenerator()
    
    def ingest_data(self) -> int:
        """Ingest machine data from files."""
        print(f"Ingesting machine data from: {self.data_dir}")

        self.machines = []
        count = 0
        for filepath in sorted(self.data_dir.rglob('*.json')):
            spec = MachineDataParser.parse_json_spec(str(filepath))
            if spec:
                self.machines.append(spec)
                count += 1
                print(f"  Loaded: {spec.name}")
        
        print(f"Ingested {count} machines")
        return count
    
    def learn_patterns(self) -> int:
        _refuse_ml_operation(ML_LEARN_UNAVAILABLE_DETAIL)

    def generate_machines(
        self,
        machine_type: str,
        count: int = 1,
        parameters: Dict[str, float] = None
    ) -> List[GeneratedMachine]:
        _refuse_ml_operation(MACHINE_GENERATION_UNAVAILABLE_DETAIL)

    def get_typical_parameters(self, machine_type: str) -> Dict[str, float]:
        _refuse_ml_operation(MACHINE_GENERATION_UNAVAILABLE_DETAIL)

    def generate_code(self, machine: GeneratedMachine) -> Dict[str, str]:
        _refuse_ml_operation(MACHINE_GENERATION_UNAVAILABLE_DETAIL)

    def save_output(self, machine: GeneratedMachine, output_dir: str = './generated'):
        _refuse_ml_operation(MACHINE_GENERATION_UNAVAILABLE_DETAIL)

    def generate_usd(self, machine: GeneratedMachine, output_dir: str) -> Optional[str]:
        _refuse_ml_operation(MACHINE_GENERATION_UNAVAILABLE_DETAIL)

    # ------------------------------------------------------------------
    # HUGGING FACE DATASETS INTEGRATION (resource-efficient, CPU-safe)
    # ------------------------------------------------------------------
    def load_hf_dataset(self, dataset_path: Optional[str] = None) -> Optional[dict]:
        """Load and verify dataset using HF datasets library.
        Returns verified dataset info or None if unavailable."""
        if not HF_DATASETS_AVAILABLE:
            logger.info("datasets library not available — using raw JSONL.")
            return None
        try:
            from datasets import load_dataset
            target = dataset_path or str(Path(self.data_dir) / "szm_unsloth_dataset.jsonl")
            ds = load_dataset("json", data_files=target, split="train")
            info = {
                "dataset_path": target,
                "size": len(ds),
                "columns": list(ds.column_names) if hasattr(ds, 'column_names') else list(ds.features.keys()) if hasattr(ds, 'features') else [],
                "verified": True,
            }
            print(f"[HF] Loaded dataset from {target}: {ds.info}")
            return info
        except Exception as exc:
            print(f"[HF] Dataset could not be loaded; no AI result was generated: {exc}")
            return None

    def push_to_hf_hub(self, repo_id: str = "szm_forge/machine-spec-training", private: bool = False):
        """Push the dataset JSONL file to Hugging Face Hub for versioning.
        Uses only the lightweight dataset file — no model weights."""
        if not HF_HUB_AVAILABLE or not HF_DATASETS_AVAILABLE:
            print("[HF] huggingface-hub / datasets not installed — cannot push to hub.")
            return False
        try:
            from huggingface_hub import HfApi
            dataset_file = Path(self.data_dir) / "szm_unsloth_dataset.jsonl"
            if not dataset_file.exists():
                print(f"[HF] No dataset file to push: {dataset_file}")
                return False
            api = HfApi()
            api.create_repo(repo_id, repo_type="dataset", exist_ok=True, private=private)
            api.upload_file(
                path_or_fileobj=str(dataset_file),
                path_in_repo="szm_unsloth_dataset.jsonl",
                repo_id=repo_id,
                repo_type="dataset",
            )
            print(f"[HF] Pushed dataset to https://huggingface.co/datasets/{repo_id}")
            return True
        except Exception as exc:
            print(f"[HF] Push to hub failed (expected for free/local workflows): {exc}")
            return False

# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="SZM Forge Machine Learning Training")
    parser.add_argument('--data_dir', default='./machine_data', help='Machine data directory')
    parser.add_argument('--output_dir', default='./generated', help='Output directory')
    parser.add_argument('--ingest', action='store_true', help='Ingest real machine JSON files')
    parser.add_argument('--learn', action='store_true', help='Learn patterns (currently unavailable)')
    parser.add_argument('--generate', action='store_true', help='Generate machines (currently unavailable)')
    parser.add_argument('--type', default='cnc_mill', help='Machine type to generate')
    parser.add_argument('--count', type=int, default=1, help='Number of machines to generate')
    parser.add_argument('--params', help='Parameters as JSON string')
    parser.add_argument('--load-dataset', action='store_true', help='Load dataset via HF datasets (CPU-safe, no model weights)')
    parser.add_argument('--push-to-hub', action='store_true', help='Push dataset JSONL to HF Hub')
    parser.add_argument('--hub-repo-id', default='szm_forge/machine-spec-training', help='HF Hub dataset repo ID')
    args = parser.parse_args()

    pipeline = MachineLearningPipeline(args.data_dir)
    try:
        if args.ingest or args.learn:
            count = pipeline.ingest_data()
            if count == 0:
                print("No machine data found; refusing to create sample training data.", file=sys.stderr)
                return 2
        if args.learn:
            pipeline.learn_patterns()
        if args.generate:
            try:
                params = json.loads(args.params) if args.params else None
            except json.JSONDecodeError as exc:
                print(f"Invalid --params JSON: {exc}", file=sys.stderr)
                return 2
            machines = pipeline.generate_machines(args.type, args.count, params)
            for machine in machines:
                print(f"\nGenerated: {machine.name}")
                output = pipeline.save_output(machine, args.output_dir)
                print(f"  Saved to: {output}")
        if args.load_dataset:
            info = pipeline.load_hf_dataset()
            if info:
                print(f"[HF] Dataset verified: {info['size']} rows, columns={info['columns']}")
        if args.push_to_hub:
            pipeline.push_to_hf_hub(repo_id=args.hub_repo_id, private=False)
    except AIProviderUnavailable as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


def create_sample_data(output_dir: str):
    """Refuse to fabricate training data; real input files must be supplied."""
    _refuse_ml_operation(MACHINE_GENERATION_UNAVAILABLE_DETAIL)


if __name__ == '__main__':
    sys.exit(main())
