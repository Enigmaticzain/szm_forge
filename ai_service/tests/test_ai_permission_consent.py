"""Permission and consent tests — Plan 06 batch 06I (Arena AI lane A6).

Scope: the in-tree permission surface at the base SHA:
- auth_core JWT semantics (forgery, expiry, tampering — fail closed),
- user/project permission bookkeeping (fail closed on unknown users),
- AI self-mutation containment and audit (EvolutionSandbox rollback/adoption),
- orchestrator tool execution: unregistered-tool refusal and audit trail.

The G5 consent / typed-preview / stale-guard mutation gate is NOT present at
this base SHA (06A integration is owned by lane A0) — that contract is an
explicit skip below, not a silent pass.

Stdlib + pytest only — no network, no model weights.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

AI_SERVICE_DIR = str(Path(__file__).resolve().parents[1])
REPO_ROOT = str(Path(__file__).resolve().parents[2])
for p in (AI_SERVICE_DIR, REPO_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

import auth.auth_core as auth_core
import agentic_system
import sandbox as sandbox_mod


# ====================== token forgery / expiry ======================


class TestTokenSecurity:
    def test_valid_token_roundtrip(self, monkeypatch):
        monkeypatch.setattr(auth_core, "SECRET_KEY", "test-secret")
        monkeypatch.setattr(auth_core, "TOKEN_EXPIRE_SECONDS", 60)
        token = auth_core.create_token("alice")
        assert auth_core.verify_token(token) == "alice"

    def test_expired_token_rejected(self, monkeypatch):
        monkeypatch.setattr(auth_core, "SECRET_KEY", "test-secret")
        monkeypatch.setattr(auth_core, "TOKEN_EXPIRE_SECONDS", -1)
        token = auth_core.create_token("alice")
        assert auth_core.verify_token(token) is None

    def test_tampered_payload_rejected(self, monkeypatch):
        monkeypatch.setattr(auth_core, "SECRET_KEY", "test-secret")
        monkeypatch.setattr(auth_core, "TOKEN_EXPIRE_SECONDS", 60)
        token = auth_core.create_token("alice")
        header, payload, sig = token.split(".")
        import base64
        import json

        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        data["sub"] = "admin"
        new_payload = base64.urlsafe_b64encode(
            json.dumps(data).encode()
        ).rstrip(b"=").decode()
        forged = f"{header}.{new_payload}.{sig}"
        assert auth_core.verify_token(forged) is None

    def test_tampered_signature_rejected(self, monkeypatch):
        monkeypatch.setattr(auth_core, "SECRET_KEY", "test-secret")
        monkeypatch.setattr(auth_core, "TOKEN_EXPIRE_SECONDS", 60)
        token = auth_core.create_token("alice")
        header, payload, sig = token.split(".")
        forged = f"{header}.{payload}.{sig[:-2]}AA"
        assert auth_core.verify_token(forged) is None

    def test_alg_none_forgery_rejected(self, monkeypatch):
        monkeypatch.setattr(auth_core, "SECRET_KEY", "test-secret")
        import base64
        import json

        header = base64.urlsafe_b64encode(
            json.dumps({"alg": "none", "typ": "JWT"}).encode()
        ).rstrip(b"=").decode()
        payload = base64.urlsafe_b64encode(
            json.dumps({"sub": "admin", "exp": 9999999999}).encode()
        ).rstrip(b"=").decode()
        assert auth_core.verify_token(f"{header}.{payload}.") is None

    def test_wrong_secret_rejected(self, monkeypatch):
        monkeypatch.setattr(auth_core, "SECRET_KEY", "secret-a")
        token = auth_core.create_token("alice")
        monkeypatch.setattr(auth_core, "SECRET_KEY", "secret-b")
        assert auth_core.verify_token(token) is None

    @pytest.mark.parametrize("bad", ["", "garbage", "a.b", "a.b.c.d", "..."])
    def test_malformed_tokens_fail_closed(self, bad):
        assert auth_core.verify_token(bad) is None


# ====================== user / project permissions ======================


class TestUserProjectPermissions:
    def setup_method(self):
        auth_core._users.clear()

    def test_duplicate_registration_rejected(self):
        assert auth_core.register_user("bob", "pw") is True
        assert auth_core.register_user("bob", "other") is False

    def test_wrong_password_rejected(self):
        auth_core.register_user("bob", "pw")
        assert auth_core.authenticate_user("bob", "pw") is True
        assert auth_core.authenticate_user("bob", "wrong") is False
        assert auth_core.authenticate_user("ghost", "pw") is False

    def test_unknown_user_operations_fail_closed(self):
        assert auth_core.add_user_project("ghost", "proj") is False
        assert auth_core.remove_user_project("ghost", "proj") is False
        assert auth_core.get_user_projects("ghost") == []

    def test_project_grant_and_revoke(self):
        auth_core.register_user("bob", "pw")
        assert auth_core.add_user_project("bob", "gearbox") is True
        assert auth_core.get_user_projects("bob") == ["gearbox"]
        assert auth_core.add_user_project("bob", "gearbox") is True  # idempotent
        assert auth_core.get_user_projects("bob") == ["gearbox"]
        assert auth_core.remove_user_project("bob", "gearbox") is True
        assert auth_core.get_user_projects("bob") == []
        assert auth_core.remove_user_project("bob", "gearbox") is True  # idempotent

    def test_corrupt_password_hash_is_not_an_exception(self):
        auth_core._users["bob"] = {"password_hash": "not-a-valid-hash", "projects": []}
        assert auth_core.authenticate_user("bob", "pw") is False


# ====================== AI self-mutation containment ======================


class _FakeLoop:
    """Minimal stand-in so the sandbox never touches real training code."""

    def run_episode(self, problem=""):  # pragma: no cover - benchmarker is mocked
        raise AssertionError("benchmark must be mocked in these tests")


class TestMutationSandbox:
    def _sandbox(self):
        return sandbox_mod.EvolutionSandbox(_FakeLoop())

    def test_rollback_when_score_does_not_improve(self, monkeypatch):
        sb = self._sandbox()
        original = dict(sb.current_params)
        scores = iter([100.0, 50.0])  # baseline, then worse mutation
        monkeypatch.setattr(
            sandbox_mod.AIBenchmarker,
            "run_benchmark",
            staticmethod(lambda loop, num_runs=1: {"benchmark_score": next(scores)}),
        )
        result = sb.mutate_parameters()
        assert result["adopted"] is False
        assert sb.current_params == original, "failed mutation must roll back"
        assert result["current_params"] == original

    def test_adoption_when_score_improves(self, monkeypatch):
        sb = self._sandbox()
        scores = iter([100.0, 200.0])
        monkeypatch.setattr(
            sandbox_mod.AIBenchmarker,
            "run_benchmark",
            staticmethod(lambda loop, num_runs=1: {"benchmark_score": next(scores)}),
        )
        result = sb.mutate_parameters()
        assert result["adopted"] is True
        assert sb.best_score == 200.0
        assert result["mutation_tested"] in sb.current_params

    def test_mutation_never_escapes_declared_parameters(self, monkeypatch):
        sb = self._sandbox()
        declared = {"learning_rate", "max_iterations", "confidence_threshold"}
        assert set(sb.current_params) == declared
        monkeypatch.setattr(
            sandbox_mod.AIBenchmarker,
            "run_benchmark",
            staticmethod(lambda loop, num_runs=1: {"benchmark_score": 1.0}),
        )
        for _ in range(20):
            result = sb.mutate_parameters()
            assert result["mutation_tested"] in declared
            assert set(sb.current_params) == declared, "mutation escaped its parameter set"
            assert sb.current_params["max_iterations"] >= 1

    def test_result_is_auditable(self, monkeypatch):
        sb = self._sandbox()
        monkeypatch.setattr(
            sandbox_mod.AIBenchmarker,
            "run_benchmark",
            staticmethod(lambda loop, num_runs=1: {"benchmark_score": 1.0}),
        )
        result = sb.mutate_parameters()
        for key in ("mutation_tested", "new_value", "adopted", "score", "current_params"):
            assert key in result, f"audit record missing {key}"


# ====================== orchestrator audit / unsupported cases ======================


class TestOrchestratorAudit:
    def test_unregistered_tool_is_refused(self):
        orch = agentic_system.AgentOrchestrator("t")
        ok, output, err = orch.execute_tool("delete_everything", {})
        assert ok is False
        assert output is None
        assert "Tool not found" in err
        assert orch.state == agentic_system.AgentState.ERROR

    def test_failing_tool_is_recorded_not_hidden(self):
        orch = agentic_system.AgentOrchestrator("t")

        def boom(**kwargs):
            raise RuntimeError("solver exploded")

        orch.register_tool(
            agentic_system.Tool(
                name="boom",
                tool_type=agentic_system.ToolType.COMPUTATION,
                description="x",
                input_schema={},
                output_schema={},
                callable=boom,
            )
        )
        ok, output, err = orch.execute_tool("boom", {})
        assert ok is False
        assert "solver exploded" in err
        history = orch.get_tool_call_history()
        assert len(history) == 1
        assert history[0]["status"] == "failed"
        assert "solver exploded" in (history[0].get("error") or "")

    def test_successful_tool_records_duration(self):
        orch = agentic_system.AgentOrchestrator("t")
        orch.register_tool(
            agentic_system.Tool(
                name="ok",
                tool_type=agentic_system.ToolType.COMPUTATION,
                description="x",
                input_schema={},
                output_schema={},
                callable=lambda **kw: {"v": 1},
            )
        )
        ok, output, err = orch.execute_tool("ok", {})
        assert ok is True and output == {"v": 1} and err is None
        history = orch.get_tool_call_history()
        assert history[0]["status"] == "completed"
        assert history[0]["duration_ms"] >= 0


# ====================== G5 consent gate (not yet in tree) ======================


def test_g5_consent_preview_stale_guard_contract():
    """Contract placeholder for the G5 mutation gate: consent, typed
    preview/confirmation, stale guard, audit. Owned by 06A (lane A0)."""
    pytest.skip(
        "G5 consent/typed-preview/stale-guard mutation gate is not implemented "
        "at this base SHA; 06A integration is owned by lane A0. See "
        "docs/reports/ROADMAP_2026-12-07_PLAN_06_06I.md (batch 06I)."
    )


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
