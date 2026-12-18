"""Regression tests for the developer benchmark entry point and gate."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import forge_dev  # noqa: E402

BENCH = ROOT / "scripts" / "smoke_desktop_linux.sh"


def test_bench_profile_is_registered_and_targets_real_smoke(tmp_path):
    assert "bench" in forge_dev.PROFILES
    command = forge_dev.commands("bench", 2, tmp_path)
    assert command == [["bash", str(tmp_path / "scripts" / "smoke_desktop_linux.sh"),
                        str(tmp_path / "build-final" / "SZM_Forge")]]


def test_bench_preview_identifies_inputs_and_output(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(forge_dev.tempfile, "gettempdir", lambda: str(tmp_path))
    result = forge_dev.check("bench", 2, False, tmp_path)
    output = capsys.readouterr().out
    assert result == 0
    assert "network namespace" in output
    assert str(tmp_path / "szm-forge-bench" / "bench.json") in output
    assert "Preview only" in output


def test_bench_explicit_output_is_preserved(tmp_path, capsys, monkeypatch):
    custom = tmp_path / "provided"
    monkeypatch.setenv("SZM_SMOKE_BENCH_OUT", str(custom))
    monkeypatch.setattr(forge_dev.subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess(a[0], 0))
    assert forge_dev.check("bench", 2, True, tmp_path) == 0
    assert str(custom) in capsys.readouterr().out


def sample_receipt(*, restore=True, isolation="netns", include_frame=True):
    return {
        "schema": "szm-forge.bench/1",
        "artifact": {"sha256": "a" * 64},
        "startup": {"cold_ready_ms": 783, "warm_ready_ms": 267},
        "memory": {"peak_app_vmrss_high_water_mb": 18.3},
        "frames": {"scene": ({"p95_ms": 116.6} if include_frame else {})},
        "workloads": {"cancel": {"latency_ms": 54.18}, "pattern": {"total_ms": 5.93}},
        "network": {"isolation": isolation, "external_interfaces": []},
        "ui_probe": {"fixture_restored": restore},
    }


def check_receipt(tmp_path, monkeypatch, receipt, **env):
    path = tmp_path / "bench.json"
    import json
    path.write_text(json.dumps(receipt), encoding="utf-8")
    settings = {"SZM_SMOKE_BENCH_MAX_COLD_MS": None,
                "SZM_SMOKE_BENCH_MAX_WARM_MS": None,
                "SZM_SMOKE_BENCH_MAX_APP_PEAK_MB": None,
                "SZM_SMOKE_BENCH_MAX_FRAME_P95_MS": None,
                "SZM_SMOKE_BENCH_MAX_CANCEL_MS": None,
                "SZM_SMOKE_BENCH_MAX_PATTERN_TOTAL_MS": None}
    settings.update(env)
    for key, value in settings.items():
        if value is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, value)
    return subprocess.run(["bash", str(BENCH), "--bench-gate", str(path)],
                          capture_output=True, text=True, check=False)


def test_gate_accepts_complete_offline_receipt(tmp_path, monkeypatch):
    result = check_receipt(tmp_path, monkeypatch, sample_receipt())
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("receipt,overrides,expected", [
    (sample_receipt(include_frame=False), {}, "frame_p95_ms"),
    (sample_receipt(restore=False), {}, "fixture_restored_after_reopen"),
    (sample_receipt(), {"SZM_SMOKE_BENCH_MAX_COLD_MS": "1"}, "cold_ready_ms"),
    (sample_receipt(isolation="disabled"), {}, "network_isolation"),
])
def test_gate_rejects_skips_regressions_and_online_runs(tmp_path, monkeypatch, receipt, overrides, expected):
    result = check_receipt(tmp_path, monkeypatch, receipt, **overrides)
    assert result.returncode != 0
    assert expected in result.stdout + result.stderr
