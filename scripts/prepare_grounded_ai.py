"""Prepare and score synthetic engineering smoke fixtures without downloading weights."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import resource
import time
from urllib.parse import urlsplit


def read_tasks(source: Path) -> list[dict]:
    tasks = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("The fixture file must contain a non-empty task list.")

    groups: dict[str, str] = {}
    prompts: set[str] = set()
    ids: set[str] = set()
    for task in tasks:
        if not isinstance(task, dict):
            raise ValueError("Every fixture must be an object.")
        split = task.get("split")
        if split not in {"train", "validation", "test"} or task.get("origin") != "synthetic":
            raise ValueError("Only explicitly synthetic tasks in declared splits are admitted.")
        group = task.get("group")
        task_id = task.get("id")
        intent = task.get("intent")
        evidence = task.get("evidence")
        if not all(isinstance(value, str) and value.strip() for value in (group, task_id, intent, evidence)):
            raise ValueError("Every fixture requires a group, ID, intent, and independent oracle.")
        if "expected" not in task:
            raise ValueError("Every fixture requires an expected result.")
        if groups.setdefault(group, split) != split:
            raise ValueError(f"Group crosses splits: {group}")
        prompt = "".join(intent.casefold().split()).replace("×", "x")
        if prompt in prompts or task_id in ids:
            raise ValueError("Duplicate normalized intent or task ID.")
        prompts.add(prompt)
        ids.add(task_id)

    if set(groups.values()) != {"train", "validation", "test"}:
        raise ValueError("All three splits must be populated.")
    return tasks


def prepare(tasks: list[dict], target: Path) -> None:
    target.mkdir(parents=True, exist_ok=False)
    for split in ("train", "validation", "test"):
        with (target / f"{split}.jsonl").open("x", encoding="utf-8") as output:
            for task in tasks:
                if task["split"] == split:
                    row = {
                        "instruction": task["intent"],
                        "input": "",
                        "output": json.dumps(task["expected"]),
                        "fixture_id": task["id"],
                        "group": task["group"],
                        "origin": "synthetic",
                        "evidence": task["evidence"],
                    }
                    output.write(json.dumps(row, ensure_ascii=False) + "\n")


def evaluate(tasks: list[dict], endpoint: str, model: str) -> dict:
    url = urlsplit(endpoint)
    if (
        url.scheme != "http"
        or url.hostname not in {"127.0.0.1", "::1", "localhost"}
        or url.username
        or url.password
        or url.query
        or url.fragment
        or url.path != "/v1"
    ):
        raise ValueError("Use a loopback OpenAI-compatible /v1 endpoint.")

    from ai_service.ai.llm_provider import ProviderConfig, ProviderKind, generate

    config = ProviderConfig(
        kind=ProviderKind.OPENAI_COMPAT,
        openai_base_url=endpoint,
        openai_model=model,
        max_new_tokens=128,
        temperature=0,
    )
    contract = (
        'Return only JSON. Supported intents: inspect project returns {"kind":"inspect"}; '
        'box dimensions 0.1 to 10000 mm return kind "box", box with numeric xMm, yMm, zMm, '
        'and volumeMm3. Other intents return {"kind":"unsupported"}.'
    )
    results = []
    test_tasks = [task for task in tasks if task["split"] == "test"]
    for task in test_tasks:
        start = time.monotonic()
        response = generate(
            query=f"{contract}\nRequest: {task['intent']}",
            config=config,
        )
        predicted = None
        if response.generated:
            try:
                predicted = json.loads(response.text)
            except (ValueError, TypeError):
                pass
        results.append(
            {
                "id": task["id"],
                "provider_available": response.generated,
                "correct": predicted == task["expected"],
                "unsupported_probe": task["expected"]["kind"] == "unsupported",
                "latency_ms": round((time.monotonic() - start) * 1000, 2),
            }
        )
        if not response.generated:
            break

    complete = len(results) == len(test_tasks) and all(
        row["provider_available"] for row in results
    )
    return {
        "model": model,
        "status": "measured" if complete else "provider_unavailable",
        "held_out_count": len(test_tasks),
        "exact_match": (
            sum(row["correct"] for row in results) / len(test_tasks)
            if complete
            else None
        ),
        "client_peak_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "tasks": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("evaluation/grounded_ai/tasks.json"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--endpoint")
    parser.add_argument("--model")
    args = parser.parse_args()
    tasks = read_tasks(args.source)
    if args.output:
        prepare(tasks, args.output)
    if args.endpoint:
        if not args.model:
            parser.error("--endpoint requires --model")
        result = evaluate(tasks, args.endpoint, args.model)
        print(json.dumps(result, indent=2))
        if result["status"] != "measured":
            raise SystemExit(2)
    else:
        print(json.dumps(Counter(task["split"] for task in tasks), sort_keys=True))


if __name__ == "__main__":
    main()
