"""Offline research controls only. Read Python syntax and IDs without loading a model."""

import ast
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def default(file, key):
    parsed = ast.parse((ROOT / file).read_text())
    for node in ast.walk(parsed):
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        else:
            continue
        if any(isinstance(target, ast.Name) and target.id == key for target in targets):
            return ast.literal_eval(node.value)
    raise ValueError(f"{file} has no default for {key}")


def answer_labels(prompt, answer, eos, width):
    """Right-padded synthetic IDs. Require the entire answer and attended EOS."""
    if not prompt or not answer or len(prompt) + len(answer) + 1 > width:
        raise ValueError("missing or truncated supervision")
    used = len(prompt) + len(answer) + 1
    padding = width - used
    return {
        "input_ids": prompt + answer + [eos] * (padding + 1),
        "attention_mask": [1] * used + [0] * padding,
        "labels": [-100] * len(prompt) + answer + [eos] + [-100] * padding,
    }


def audit():
    records = json.loads((HERE.parent / "registry/leads.json").read_text())
    by_id = {item["id"]: item["name"] for item in records}
    train = default("training/colab_finetune_workflow.py", "BASE_MODEL")
    serve = default("ai_service/ai/llm_provider.py", "adapter_base_model")
    if (train, serve) != (by_id["MOD-0001"], by_id["MOD-0002"]) or train == serve:
        raise ValueError("review model defaults and update the mismatch finding")
    labels = answer_labels([7, 8, 9], [42, 43], 2, 8)
    if labels != {
        "input_ids": [7, 8, 9, 42, 43, 2, 2, 2],
        "attention_mask": [1, 1, 1, 1, 1, 1, 0, 0],
        "labels": [-100, -100, -100, 42, 43, 2, -100, -100],
    }:
        raise AssertionError("lost target token or padding leakage")
    for answer, width in (([], 8), ([42, 43], 5)):
        try:
            answer_labels([7, 8, 9], answer, 2, width)
        except ValueError:
            continue
        raise AssertionError("accepted missing or truncated answer")

    # Source dimensions, scope and assumptions are recorded in models.md.
    layers, width, intermediate, vocabulary = 24, 2048, 8192, 49152
    smol = (
        vocabulary * width + layers * (4 * width**2 + 3 * width * intermediate + 2 * width) + width
    )
    estimates = {
        "MOD-0001": smol,
        "MOD-0002": 1_540_000_000,
        "MOD-0007": 300_000_000,
        "MOD-0008": 1_500_000_000,
    }
    return {
        "trainer": train,
        "provider": serve,
        "same_base": False,
        "mask_example": labels,
        "invalid_masks_rejected": 2,
        "smol_reference_parameters": smol,
        "smol_rank8_attention_parameters": 4 * layers * 8 * (2 * width),
        "smol_fp16_kv_2048_MiB": 2 * layers * width * 2048 * 2 / 2**20,
        "vjepa_full_grid_tokens": (64 // 2) * (256 // 16) ** 2,
        "estimated_weight_GiB": {
            key: {f"{bits}bit": round(count * bits / 8 / 2**30, 3) for bits in (32, 16, 4)}
            for key, count in estimates.items()
        },
    }


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
