"""Portable, offline controls. No external REA installation is used here."""
import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ai_service.evidence import adapter

SCRIPT = (Path(__file__).resolve().parents[3] / ".agents" / "skills"
          / "szm-feature-reconstruction" / "scripts" / "inventory.py")
WASM = b"\0asm\1\0\0\0"


@pytest.fixture
def owned(tmp_path):
    target = tmp_path / "private-marker build"
    target.write_bytes(WASM)
    return target


def forbid(*args, **kwargs):
    pytest.fail("no launch allowed")


def test_default_is_opt_in_and_rejects_project_tools(monkeypatch, tmp_path, owned):
    monkeypatch.setattr(subprocess, "run", forbid)
    monkeypatch.chdir(tmp_path)
    entry = tmp_path / "scripts" / "rea.mjs"
    entry.parent.mkdir()
    entry.write_text("throw Error()")
    monkeypatch.delenv("REA_ENTRY", raising=False)
    assert not adapter.ReaAdapter().cli_entry
    for value in ("", "scripts/rea.mjs", str(entry), str(owned)):
        monkeypatch.setenv("REA_ENTRY", value)
        assert adapter.rea_version() == "unavailable"
        assert adapter.ReaAdapter().inspect_artifact(str(owned)).status == "unavailable"
    node = tmp_path / "node"
    node.write_text("exit 1")
    node.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert adapter.trusted_node() is None


def test_wrong_release_not_launched_and_config_not_cached(monkeypatch, tmp_path, owned):
    monkeypatch.setattr(subprocess, "run", forbid)
    entry = tmp_path / "scripts" / "rea.mjs"
    entry.parent.mkdir()
    entry.write_text("unverified")
    monkeypatch.setenv("REA_ENTRY", str(entry))
    assert adapter.ReaAdapter().cli_entry == str(entry)
    assert adapter.rea_version() == "unavailable"
    injected = adapter.ReaAdapter(str(entry))
    assert injected._verify_cli()
    entry.unlink()
    assert injected.inspect_artifact(str(owned)).status == "unavailable"


def test_unsafe_targets_rejected_before_launch(monkeypatch, tmp_path, owned):
    monkeypatch.setattr(subprocess, "run", forbid)
    entry = tmp_path / "trusted.mjs"
    entry.write_text("throw Error()")
    tool = adapter.ReaAdapter(str(entry))
    link = tmp_path / "alias"
    link.symlink_to(owned)
    huge = tmp_path / "large"
    with huge.open("wb") as handle:
        handle.truncate(adapter.MAX_BYTES + 1)
    for target in (link, entry, huge, tmp_path, tmp_path / ".." / owned.parent.name / owned.name,
                   "bad\x00path", "//remote/file", "-option", "missing-private-marker"):
        result = tool.inspect_artifact(str(target))
        assert result.status == "invalid_input"
        assert "private-marker" not in result.error_message


def test_injected_timeout_discards_private_streams(monkeypatch, tmp_path, owned):
    entry = tmp_path / "trusted.mjs"
    entry.write_text("throw Error()")
    monkeypatch.setenv("REA_ENTRY", "ignored")
    monkeypatch.delenv("NODE_OPTIONS", raising=False)
    monkeypatch.delenv("NODE_PATH", raising=False)
    monkeypatch.setattr(adapter, "trusted_node", lambda: sys.executable)

    def timeout(cmd, **options):
        assert cmd[1] == str(entry) and options["timeout"] == 0.25
        raise subprocess.TimeoutExpired(cmd, 0.25, output=str(owned), stderr=str(owned))

    monkeypatch.setattr(subprocess, "run", timeout)
    result = adapter.ReaAdapter(str(entry), 0.25).inspect_artifact(str(owned))
    assert result.status == "timeout" and not result.stdout and not result.stderr
    assert "private-marker" not in repr(result) + result.error_message


@pytest.mark.parametrize("remove", [False, True])
def test_configured_isolation_and_change_detection(monkeypatch, tmp_path, owned, remove):
    monkeypatch.setenv("REA_ENTRY", str(tmp_path / "scripts" / "rea.mjs"))
    monkeypatch.setenv("NODE_OPTIONS", "--require=untrusted")
    monkeypatch.setattr(adapter, "trusted_node", lambda: sys.executable)
    monkeypatch.setattr(adapter.ReaAdapter, "_verify_cli", lambda self: True)
    entry = Path(os.environ["REA_ENTRY"])
    entry.parent.mkdir()
    entry.write_text("mock")

    def runner(cmd, **options):
        assert cmd[-3:] == ["inspect-artifact", str(owned), "--json"]
        assert "--permission" in cmd and options["stdin"] == subprocess.DEVNULL
        assert set(options["env"]) == {"HOME", "USERPROFILE"}
        assert options["cwd"] == options["env"]["HOME"]
        if remove:
            owned.unlink()
        else:
            owned.write_bytes(b"changed")
        return subprocess.CompletedProcess(cmd, 0, str(owned), "")

    monkeypatch.setattr(subprocess, "run", runner)
    result = adapter.ReaAdapter().inspect_artifact(str(owned))
    assert result.status == "invalid_input" and not result.stdout and not result.stderr
    assert result.returncode == 0
    monkeypatch.setattr(adapter, "rea_version", lambda: adapter.REA_VERSION)
    monkeypatch.setattr(adapter.ReaAdapter, "inspect_artifact", lambda *args: result)
    report = runpy.run_path(str(SCRIPT))["cli"](str(owned))
    assert report["inventory_invoked"] and report["exit"] == 0
    assert report["status"] == "invalid_input" and "sha256" not in report


@pytest.mark.parametrize("output,code,status", [
    ("private-marker", 0, "invalid_output"),
    ('{"subject":null}', 0, "invalid_output"),
    ('{"category":"unsupported_target","details":"private-marker"}', 1, "unsupported"),
    ('{"subject":{"identity":{"kind":"file","sha256":"bad","format":"elf"}},'
     '"operation":"inspect_artifact"}', 0, "invalid_output"),
])
def test_cli_projection_is_fail_closed(monkeypatch, output, code, status):
    monkeypatch.setattr(adapter, "rea_version", lambda: adapter.REA_VERSION)
    result = adapter.ReaResult("command_failure" if code else "success", output, "private-marker", code)
    monkeypatch.setattr(adapter.ReaAdapter, "inspect_artifact", lambda *args: result)
    report = runpy.run_path(str(SCRIPT))["cli"]("private-marker")
    assert report["status"] == status
    assert "private-marker" not in json.dumps(report) + repr(result) + result.error_message


def run_inventory(*args, path=""):
    proc = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), *args], text=True,
                          capture_output=True, timeout=15, env={"PATH": path})
    assert "private-marker" not in proc.stdout + proc.stderr
    return proc.returncode, json.loads(proc.stdout)


def test_clean_environment_and_missing_cli(owned):
    code, result = run_inventory("--check")
    assert code == 0 and result["static"]["status"] == result["rea"]["status"] == "unavailable"
    code, result = run_inventory("--owned", str(owned), "--rea")
    assert code and result["status"] == "unavailable" and not result["inventory_invoked"]


@pytest.mark.skipif(not shutil.which("node"), reason="static reader needs Node")
def test_live_static_comparison_and_mismatch(owned):
    args = ["--owned", str(owned), "--expect"]
    for digest, expected_exit, comparison in [
        (hashlib.sha256(WASM).hexdigest(), 0, "match"), ("0" * 64, 1, "mismatch")
    ]:
        code, result = run_inventory(*args, digest, path=os.environ["PATH"])
        assert code == expected_exit and result["comparison"] == comparison
        assert result["tool"] == "forge-static"
    assert run_inventory(*args, "private-marker")[0] == 2


def test_injection_does_not_run_project_node(monkeypatch, tmp_path, owned):
    project = tmp_path / "project"
    project.mkdir()
    node = project / "node"
    node.write_text("exit 1")
    node.chmod(0o700)
    cli = tmp_path / "trusted.mjs"
    cli.write_text("throw Error()")
    monkeypatch.chdir(project)
    monkeypatch.setenv("PATH", str(project))
    monkeypatch.setattr(subprocess, "run", forbid)
    assert adapter.ReaAdapter(str(cli)).inspect_artifact(str(owned)).status == "unavailable"
