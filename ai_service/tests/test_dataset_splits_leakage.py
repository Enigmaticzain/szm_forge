"""Independent dataset-preparation tests — Plan 06 batch 06I (Arena AI lane A6).

Scope: training/dataset_splits.py and the machine_data corpus.
Covers: grouped train/val/held-out splits, determinism, leakage gates,
synthetic-vs-validated labelling, and manifest provenance.

Stdlib + pytest only — no network, no model weights.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from training.dataset_splits import (
    LABEL_NEEDS_REVIEW,
    LABEL_SYNTHETIC,
    LABEL_VALIDATED,
    build_splits,
    check_written,
    label_row,
    leakage_report,
    load_rows,
    normalize_instruction,
    write_splits,
)

TRAIN_PATH = REPO_ROOT / "machine_data" / "train.jsonl"
VAL_PATH = REPO_ROOT / "machine_data" / "val.jsonl"
EVAL_PATH = REPO_ROOT / "machine_data" / "eval" / "eval_smoke.jsonl"
SPLITS_DIR = REPO_ROOT / "machine_data" / "splits"


def _all_rows():
    return load_rows(TRAIN_PATH) + load_rows(VAL_PATH)


# ====================== labelling ======================


class TestLabelling:
    def test_verified_rows_labelled_validated(self):
        rows = _all_rows()
        labels = {label_row(r) for r in rows}
        assert LABEL_VALIDATED in labels
        assert LABEL_NEEDS_REVIEW in labels

    def test_synthetic_provenance_never_promoted(self):
        eval_rows = load_rows(EVAL_PATH)
        assert eval_rows
        for row in eval_rows:
            assert label_row(row) == LABEL_SYNTHETIC

    def test_unverified_rows_stay_needs_review(self):
        row = {"instruction": "x", "verified": "needs_review"}
        assert label_row(row) == LABEL_NEEDS_REVIEW

    def test_unknown_verification_defaults_to_needs_review(self):
        assert label_row({"instruction": "x"}) == LABEL_NEEDS_REVIEW


# ====================== grouping and determinism ======================


class TestGroupedSplits:
    def test_normalisation_groups_near_duplicates(self):
        a = normalize_instruction("Calculate the Stress on a Shaft?")
        b = normalize_instruction("calculate the stress on a shaft")
        assert a == b

    def test_duplicate_instructions_share_one_split(self):
        rows = [
            {"instruction": "Question A", "verified": "verified", "output": "1"},
            {"instruction": "question a", "verified": "verified", "output": "2"},
            {"instruction": "Question B", "verified": "verified", "output": "3"},
            {"instruction": "Question C", "verified": "verified", "output": "4"},
        ]
        splits = build_splits(rows, seed=1)
        where = {}
        for name, srows in splits.items():
            for r in srows:
                where[id(r)] = name
        assert where[id(rows[0])] == where[id(rows[1])]

    def test_deterministic_for_fixed_seed(self):
        rows = _all_rows()
        a = build_splits(rows, seed=7)
        b = build_splits(rows, seed=7)
        for name in a:
            assert [r["instruction"] for r in a[name]] == [r["instruction"] for r in b[name]]

    def test_all_rows_assigned_exactly_once(self):
        rows = _all_rows()
        splits = build_splits(rows, seed=42)
        total = sum(len(v) for v in splits.values())
        assert total == len(rows)

    def test_ratios_must_sum_to_one(self):
        with pytest.raises(ValueError):
            build_splits(_all_rows(), ratios={"train": 0.9, "val": 0.2})


# ====================== leakage gates ======================


class TestLeakage:
    def test_grouped_splits_are_leak_free(self):
        report = leakage_report(build_splits(_all_rows(), seed=42))
        assert report["leak_free"] is True
        for pair in report["pairwise"].values():
            assert pair["normalized_instruction_overlap"] == []
            assert pair["exact_instruction_overlap"] == []

    def test_leakage_detected_when_forced(self):
        bad = {
            "train": [{"instruction": "Same question", "output": "a"}],
            "val": [{"instruction": "same question.", "output": "a"}],
        }
        report = leakage_report(bad)
        assert report["leak_free"] is False

    def test_repo_train_val_files_have_no_instruction_overlap(self):
        train_keys = {normalize_instruction(r["instruction"]) for r in load_rows(TRAIN_PATH)}
        val_keys = {normalize_instruction(r["instruction"]) for r in load_rows(VAL_PATH)}
        assert train_keys & val_keys == set()

    def test_eval_fixtures_disjoint_from_training_corpus(self):
        corpus = {normalize_instruction(r["instruction"]) for r in _all_rows()}
        for row in load_rows(EVAL_PATH):
            assert normalize_instruction(row["question"]) not in corpus


# ====================== generated artifacts ======================


class TestWrittenSplits:
    def test_write_and_recheck(self, tmp_path):
        rows = _all_rows()
        splits = build_splits(rows, seed=42)
        manifest = write_splits(
            splits, tmp_path, seed=42,
            sources=[TRAIN_PATH, VAL_PATH],
        )
        assert (tmp_path / "manifest.json").is_file()
        assert (tmp_path / "train.jsonl").is_file()
        assert (tmp_path / "val.jsonl").is_file()
        assert (tmp_path / "heldout.jsonl").is_file()

        ok, problems = check_written(tmp_path)
        assert ok, problems

        # Manifest carries provenance: hashes, counts, labels, leakage gate.
        assert manifest["leakage"]["leak_free"] is True
        assert manifest["seed"] == 42
        assert len(manifest["sources"]) == 2
        for src in manifest["sources"]:
            assert len(src["sha256"]) == 64
        assert manifest["summary"]["train"]["rows"] > 0
        assert manifest["summary"]["val"]["rows"] > 0
        assert manifest["summary"]["heldout"]["rows"] > 0
        for name in ("train", "val", "heldout"):
            labels = manifest["summary"][name]["labels"]
            assert set(labels) <= {LABEL_VALIDATED, LABEL_NEEDS_REVIEW, LABEL_SYNTHETIC}

    def test_no_synthetic_rows_in_training_splits_from_train_val_sources(self):
        """train/val sources contain no synthetic rows; guard stays true."""
        rows = _all_rows()
        assert all(label_row(r) != LABEL_SYNTHETIC for r in rows)

    def test_checked_splits_in_repo_dir(self):
        """If machine_data/splits has been generated, it must stay leak-free."""
        if not (SPLITS_DIR / "manifest.json").is_file():
            pytest.skip("machine_data/splits not generated in this checkout")
        ok, problems = check_written(SPLITS_DIR)
        assert ok, problems
        manifest = json.loads((SPLITS_DIR / "manifest.json").read_text())
        assert manifest["leakage"]["leak_free"] is True


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
