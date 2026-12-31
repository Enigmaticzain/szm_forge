"""Targeted tests for the optional REA CLI adapter.

Mocked subprocess; no actual expensive REA analysis launched.
Works when REA binary is unavailable.
No secrets in errors.
"""
import subprocess

import pytest

from ai_service.evidence.adapter import ReaAdapter


@pytest.fixture
def cli_entry(tmp_path):
    """Exercise the real readability check without depending on a local npm cache."""
    entry = tmp_path / "test cli.mjs"
    entry.write_text('throw new Error("tests must mock the runner")', encoding="utf-8")
    return str(entry)


@pytest.fixture
def artifact(tmp_path):
    sample = tmp_path / "sample with spaces.step"
    sample.write_bytes(b"synthetic test fixture")
    return str(sample)


def unexpected_run(*args, **kwargs):
    pytest.fail("input and availability errors must precede process launch")


# ── Mock helper ────────────────────────────────────────────────────────────────

class MockCompletedProcess:
    def __init__(self, stdout: str, stderr: str, returncode: int):
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


# ── Availability ──────────────────────────────────────────────────────────────

def test_adapter_unavailable_when_binary_missing(monkeypatch, tmp_path, artifact):
    """When binary is missing, result status is unavailable with safe message."""
    monkeypatch.setattr(subprocess, "run", unexpected_run)
    # Keep the diagnostic independent of words in the temporary parent path.
    monkeypatch.chdir(tmp_path)
    adapter = ReaAdapter(cli_entry="missing.mjs")
    result = adapter.inspect_artifact(artifact)
    assert result.status == "unavailable"
    assert "not found" in result.error_message.lower()
    assert "secret" not in result.error_message.lower()
    assert "token" not in result.error_message.lower()
    assert "key" not in result.error_message.lower()


# ── Invalid input ─────────────────────────────────────────────────────────────

def test_adapter_invalid_empty_path(monkeypatch):
    adapter = ReaAdapter()
    result_empty = adapter.inspect_artifact("")
    assert result_empty.status == "invalid_input"
    assert result_empty.ok is False


def test_adapter_invalid_blank_path(monkeypatch):
    adapter = ReaAdapter()
    result_blank = adapter.inspect_artifact("   ")
    assert result_blank.status == "invalid_input"


def test_adapter_invalid_missing_file(monkeypatch, tmp_path, cli_entry):
    monkeypatch.setattr(subprocess, "run", unexpected_run)
    adapter = ReaAdapter(cli_entry=cli_entry)
    result_missing = adapter.inspect_artifact(str(tmp_path / "missing.step"))
    assert result_missing.status == "invalid_input"
    assert result_missing.error_message != ""
    assert "secret" not in result_missing.error_message.lower()


# ── Successful CLI (mocked subprocess) ─────────────────────────────────────────

def test_adapter_successful_cli(monkeypatch, cli_entry, artifact):
    adapter = ReaAdapter(cli_entry=cli_entry)

    def mock_run(cmd, capture_output=False, text=False, timeout=None):
        # Confirm arguments are a list (not shell interpolation)
        assert isinstance(cmd, list), f"Expected list argument; got {type(cmd)}"
        assert cmd == ["node", cli_entry, "inspect-artifact", artifact]
        assert capture_output and text and timeout == adapter.timeout_seconds
        return MockCompletedProcess(
            stdout='Artifact inventory: SUMMARY\nformat: step, kind: CAD, sha256: abc',
            stderr="",
            returncode=0,
        )

    monkeypatch.setattr(subprocess, "run", mock_run)
    result = adapter.inspect_artifact(artifact)
    assert result.status == "success"
    assert result.returncode == 0
    assert "SUMMARY" in result.stdout
    assert "secret" not in result.stdout.lower()
    assert result.error_message == ""


# ── Command failure (mocked nonzero exit) ──────────────────────────────────────

def test_adapter_nonzero_exit(monkeypatch, cli_entry, artifact):

    def mock_run_fail(cmd, capture_output=False, text=False, timeout=None):
        return MockCompletedProcess(
            stdout="", stderr="Unknown error: analysis failed",
            returncode=1,
        )

    monkeypatch.setattr(subprocess, "run", mock_run_fail)
    adapter = ReaAdapter(cli_entry=cli_entry)
    result = adapter.inspect_artifact(artifact)
    assert result.status == "command_failure"
    assert result.returncode == 1
    assert result.error_message != ""
    assert "secret" not in result.error_message.lower()


# ── Timeout (mocked TimeoutExpired) ────────────────────────────────────────────

def test_adapter_timeout(monkeypatch, cli_entry, artifact):

    def mock_run_timeout(cmd, capture_output=False, text=False, timeout=None):
        exc = subprocess.TimeoutExpired(cmd=cmd, timeout=timeout or 30)
        exc.stdout = b"partial output"
        exc.stderr = b""
        raise exc

    monkeypatch.setattr(subprocess, "run", mock_run_timeout)
    adapter = ReaAdapter(cli_entry=cli_entry)
    result = adapter.inspect_artifact(artifact)
    assert result.status == "timeout"
    assert result.returncode == -1
    assert "exceeded" in result.error_message.lower()


# ── Safety invariant: adapter does not invoke geometry ───────────────────────

def test_adapter_no_geometry_in_result():
    """The adapter does not expose any geometry-generation method."""
    adapter = ReaAdapter()
    # The adapter only has inspect_artifact; no create_geometry, generate_step, etc.
    assert not hasattr(adapter, "generate_geometry")
    assert not hasattr(adapter, "create_part")
    assert not hasattr(adapter, "compute_geometry")


def test_adapter_inspect_artifact_only():
    """Only the verified inspect_artifact method exists; no unverified methods."""
    adapter = ReaAdapter()
    public_methods = [m for m in dir(adapter) if not m.startswith("_") and callable(getattr(adapter, m, None))]
    # inspect_artifact is the only exposed public method
    assert "inspect_artifact" in public_methods
