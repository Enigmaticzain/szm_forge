"""Grouped train/validation/held-out split builder with leakage checks.

Plan 06 / 06C (batch 06I): "Grouped train/validation/held-out splits, leakage
tests, label synthetic vs validated."

Design decisions (honest by construction):
- Every row gets an explicit data label: "validated" (verified provenance),
  "needs_review" (unverified content), or "synthetic" (generated fixtures).
  Synthetic rows are labelled and reported; they are never silently promoted.
- Rows are grouped by normalised instruction text so near-duplicate questions
  can never straddle splits (leakage guard).
- Split assignment is deterministic for a given seed.
- The leakage report gates on normalised-instruction overlap (leak_free) and
  additionally reports exact-instruction and exact-output overlaps as warnings.
- Generated split files carry a manifest with source SHA-256 hashes, seed,
  counts per label and the leakage report.

Usage:
    python3 training/dataset_splits.py --build          # write machine_data/splits/
    python3 training/dataset_splits.py --check          # re-verify written splits

This module does not invent engineering content; it only partitions and
labels rows that already exist in machine_data/*.jsonl.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCES = [REPO_ROOT / "machine_data" / "train.jsonl", REPO_ROOT / "machine_data" / "val.jsonl"]
DEFAULT_OUT_DIR = REPO_ROOT / "machine_data" / "splits"

LABEL_VALIDATED = "validated"
LABEL_NEEDS_REVIEW = "needs_review"
LABEL_SYNTHETIC = "synthetic"
KNOWN_LABELS = (LABEL_VALIDATED, LABEL_NEEDS_REVIEW, LABEL_SYNTHETIC)

SCHEMA_VERSION = 1


def load_rows(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            raise ValueError(f"{path}:{line_no}: row is not a JSON object")
        rows.append(obj)
    return rows


def normalize_instruction(text: str) -> str:
    """Grouping key: lowercase, collapse whitespace, strip trailing punctuation."""
    low = (text or "").lower().strip()
    low = re.sub(r"\s+", " ", low)
    low = low.rstrip(".?!。！？ ")
    return low


def label_row(row: Dict[str, Any]) -> str:
    """Explicit data label for one row: synthetic / validated / needs_review."""
    provenance = str(row.get("provenance", "")).lower()
    if "synthetic" in provenance:
        return LABEL_SYNTHETIC
    verified = str(row.get("verified", "")).lower()
    if verified == "verified":
        return LABEL_VALIDATED
    if verified in ("needs_review", "unverified", ""):
        return LABEL_NEEDS_REVIEW
    return LABEL_NEEDS_REVIEW


def group_key(row: Dict[str, Any]) -> str:
    return normalize_instruction(str(row.get("instruction", row.get("question", ""))))


def build_splits(
    rows: Sequence[Dict[str, Any]],
    seed: int = 42,
    ratios: Optional[Dict[str, float]] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """Deterministic grouped split. All rows sharing a normalised instruction
    land in exactly one split. Ratios are row-count targets; greedy assignment
    of (seed-shuffled) groups fills the split furthest below its target."""
    ratios = dict(ratios or {"train": 0.7, "val": 0.15, "heldout": 0.15})
    total_ratio = sum(ratios.values())
    if abs(total_ratio - 1.0) > 1e-6:
        raise ValueError(f"ratios must sum to 1.0, got {ratios}")
    if not rows:
        return {name: [] for name in ratios}

    groups: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(group_key(row), []).append(row)

    keys = sorted(groups.keys())
    random.Random(seed).shuffle(keys)

    n = len(rows)
    targets = {name: ratio * n for name, ratio in ratios.items()}
    filled = {name: 0 for name in ratios}
    assignment: Dict[str, str] = {}
    for key in keys:
        size = len(groups[key])
        # Fill the split with the largest remaining deficit; ties -> earlier
        # insertion order of ratios (train first).
        split = max(ratios, key=lambda name: (targets[name] - filled[name], -list(ratios).index(name)))
        assignment[key] = split
        filled[split] += size

    out: Dict[str, List[Dict[str, Any]]] = {name: [] for name in ratios}
    for row in rows:
        out[assignment[group_key(row)]].append(row)
    return out


def leakage_report(splits: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    """Overlap between splits. leak_free gates on normalised instructions."""
    names = list(splits)
    norm = {name: [normalize_instruction(str(r.get("instruction", r.get("question", "")))) for r in rows]
            for name, rows in splits.items()}
    exact = {name: [str(r.get("instruction", r.get("question", ""))) for r in rows]
             for name, rows in splits.items()}
    outputs = {name: [str(r.get("output", "")) for r in rows if str(r.get("output", "")).strip()]
               for name, rows in splits.items()}

    overlaps: Dict[str, Any] = {}
    instruction_leak = False
    warnings: List[str] = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            norm_overlap = sorted(set(norm[a]) & set(norm[b]))
            exact_overlap = sorted(set(exact[a]) & set(exact[b]))
            output_overlap = sorted(set(outputs[a]) & set(outputs[b]))
            key = f"{a}|{b}"
            overlaps[key] = {
                "normalized_instruction_overlap": norm_overlap,
                "exact_instruction_overlap": exact_overlap,
                "output_text_overlap": output_overlap,
            }
            if norm_overlap or exact_overlap:
                instruction_leak = True
            if output_overlap:
                warnings.append(f"{key}: {len(output_overlap)} identical output text(s) across splits")
    return {
        "leak_free": not instruction_leak,
        "pairwise": overlaps,
        "warnings": warnings,
        "gate": "leak_free gates on normalized/exact instruction overlap; output-text overlap is a warning",
    }


def summarize(splits: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    summary: Dict[str, Any] = {}
    for name, rows in splits.items():
        labels: Dict[str, int] = {}
        for row in rows:
            lab = label_row(row)
            labels[lab] = labels.get(lab, 0) + 1
        summary[name] = {"rows": len(rows), "labels": labels}
    return summary


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_splits(
    splits: Dict[str, List[Dict[str, Any]]],
    out_dir: Path,
    seed: int,
    sources: Sequence[Path],
    extra_manifest: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, rows in splits.items():
        path = out_dir / f"{name}.jsonl"
        with path.open("w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    manifest: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "generator": "training/dataset_splits.py",
        "seed": seed,
        "sources": [
            {"path": str(p.relative_to(REPO_ROOT)), "sha256": _sha256(p), "rows": len(load_rows(p))}
            for p in sources
        ],
        "summary": summarize(splits),
        "leakage": leakage_report(splits),
        "labels_defined": {
            LABEL_VALIDATED: "row carries verified='verified' provenance",
            LABEL_NEEDS_REVIEW: "row content not independently verified",
            LABEL_SYNTHETIC: "generated fixture; never training evidence",
        },
        "disclaimer": (
            "Splits partition the existing machine_data rows only; content "
            "provenance is unchanged. Synthetic rows are labelled, never "
            "promoted to validated."
        ),
    }
    if extra_manifest:
        manifest.update(extra_manifest)
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def check_written(out_dir: Path) -> Tuple[bool, List[str]]:
    """Re-verify previously written split files against the leakage gate."""
    problems: List[str] = []
    splits = {}
    for name in ("train", "val", "heldout"):
        path = out_dir / f"{name}.jsonl"
        if not path.is_file():
            problems.append(f"missing split file: {path}")
            continue
        splits[name] = load_rows(path)
    if problems:
        return False, problems
    report = leakage_report(splits)
    if not report["leak_free"]:
        problems.append("instruction leakage detected between splits")
    for name, rows in splits.items():
        if name != "heldout" and not rows:
            problems.append(f"split '{name}' is empty")
    return not problems, problems


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build grouped train/val/held-out splits with leakage checks.")
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default=str(DEFAULT_OUT_DIR))
    args = parser.parse_args(argv)

    out_dir = Path(args.out)
    if args.build:
        rows: List[Dict[str, Any]] = []
        for src in DEFAULT_SOURCES:
            rows.extend(load_rows(src))
        splits = build_splits(rows, seed=args.seed)
        manifest = write_splits(splits, out_dir, seed=args.seed, sources=DEFAULT_SOURCES)
        print(json.dumps({"summary": manifest["summary"], "leakage": {"leak_free": manifest["leakage"]["leak_free"]}}, indent=2))
        if not manifest["leakage"]["leak_free"]:
            print("LEAKAGE DETECTED — splits are NOT safe to use.", flush=True)
            return 1
        return 0
    if args.check:
        ok, problems = check_written(out_dir)
        print(json.dumps({"ok": ok, "problems": problems}, indent=2))
        return 0 if ok else 1
    parser.error("choose --build or --check")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
