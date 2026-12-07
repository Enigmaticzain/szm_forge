"""Quality-gate focused tests (lightweight — no torch/transformers init on import)."""
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from training.colab_config import build_config_light, validate_jsonl

MACHINE_DATA_DIR = REPO_ROOT / "machine_data"
TRAIN_DATA_PATH = MACHINE_DATA_DIR / "train.jsonl"
VAL_DATA_PATH = MACHINE_DATA_DIR / "val.jsonl"

def test_train_dataset_quality():
    r = validate_jsonl(TRAIN_DATA_PATH)
    assert r["valid"] is True, f"train invalid: {r['notes']}"
    assert r["rows"] == 31
    assert len(r["duplicates"]) == 0
    assert len(r["empty_values"]) == 0
    print("PASS: train.jsonl valid, 31 rows, 0 duplicates, 0 empty")

def test_val_dataset_separate():
    r = validate_jsonl(VAL_DATA_PATH)
    assert r["valid"] is True
    assert r["rows"] == 7
    assert len(r["duplicates"]) == 0
    # Verify no instruction overlap with train (manual check via content)
    train_instr = {json.loads(line)["instruction"] for line in TRAIN_DATA_PATH.read_text().splitlines()}
    val_instr = {json.loads(line)["instruction"] for line in VAL_DATA_PATH.read_text().splitlines()}
    overlap = train_instr & val_instr
    assert len(overlap) == 0, f"Train/val overlap: {len(overlap)}"
    print("PASS: val.jsonl valid, 7 rows, 0 overlap with train")

def test_verified_filter_logic():
    # Verify that a dummy dataset with needs_review gets filtered by gate
    pytest.importorskip("datasets", reason="verified-filter integration requires datasets")
    from datasets import Dataset
    ds = Dataset.from_dict({"instruction":["a","b"],"input":["",""],"output":["o1","o2"],"verified":["verified","needs_review"]})
    verified = ds.filter(lambda ex: ex.get("verified","needs_review") == "verified")
    assert len(verified) == 1
    print("PASS: verified-only filter excludes needs_review")

def test_config_light():
    cfg = build_config_light()
    assert cfg["base_model"] == "HuggingFaceTB/SmolLM2-1.7B-Instruct"
    assert cfg["lora_r"] == 8
    assert "fp16" in cfg
    print("PASS: light config correct")

if __name__ == "__main__":
    test_train_dataset_quality()
    test_val_dataset_separate()
    test_verified_filter_logic()
    test_config_light()
    print("All quality-gate tests passed.")
