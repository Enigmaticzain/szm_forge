"""Report safe identity fields only. Run from a trusted Forge checkout with -I."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
from ai_service.evidence.adapter import REA_VERSION, ReaAdapter, checked_artifact, rea_version, trusted_node

DIGEST = re.compile(r"[a-fA-F0-9]{64}")


def local(artifact=None):
    result = {"tool": "forge-static", "status": "unavailable"}
    try:
        node = trusted_node()
        if node:
            args = ["--check"] if artifact is None else [artifact, "--full-hash"]
            proc = subprocess.run(
                [node, str(HERE / "inspect-artifact.mjs"), *args],
                timeout=12, capture_output=True, text=True, env={}, stdin=subprocess.DEVNULL,
            )
            # Only the repository reader generates this bounded, path-free schema.
            data = json.loads(proc.stdout)
            if isinstance(data, dict) and data.get("tool") == "forge-static":
                return data
    except subprocess.TimeoutExpired:
        result["status"] = "timeout"
    except (ValueError, OSError, RuntimeError):
        pass
    return result


def cli(artifact=None):
    version = rea_version()
    report = {"tool": "rea-agents", "version": None, "status": version, "inventory_invoked": False}
    if version != REA_VERSION:
        return report
    report.update(version=version, status="available")
    if artifact is None:
        return report
    result = ReaAdapter().inspect_artifact(artifact)
    report.update(status=result.status, inventory_invoked=result.returncode is not None,
                  exit=result.returncode, limits="Identity only. No build ID or parity conclusion.")
    if result.status not in {"success", "command_failure"}:
        return report
    try:
        data = json.loads(result.stdout)
        if not result.ok:
            if data.get("category") == "unsupported_target":
                report["status"] = "unsupported"
            return report
        report["status"] = "invalid_output"
        identity = data["subject"]["identity"]
        digest, kind = identity["sha256"], identity["format"]
        if (data["operation"] == "inspect_artifact" and identity["kind"] == "file"
                and DIGEST.fullmatch(digest) and kind in {"elf", "pe", "mach-o", "macho", "wasm"}):
            report.update(status="observed", sha256=digest.lower(), format=kind)
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        if result.ok:
            report["status"] = "invalid_output"
    return report


def main(args):
    if args.check:
        if args.expect or args.rea:
            return {"status": "invalid_input"}, 2
        return {"static": local(), "rea": cli()}, 0
    if args.expect is not None and not DIGEST.fullmatch(args.expect):
        return {"status": "invalid_input"}, 2
    # Do not even version-probe a tool if the caller selected it as the target.
    try:
        target, _ = checked_artifact(args.owned)
        tools = [trusted_node(), HERE / "inspect-artifact.mjs", __file__]
        if args.rea and ReaAdapter().cli_entry:
            tools.append(ReaAdapter().cli_entry)
        if any(tool and Path(tool).is_file() and target.samefile(tool) for tool in tools):
            return {"status": "invalid_input"}, 2
    except (OSError, RuntimeError, ValueError):
        return {"status": "invalid_input"}, 2
    result = cli(args.owned) if args.rea else local(args.owned)
    result["comparison"] = "not_checked"
    if result["status"] != "observed":
        return result, 1
    if args.expect:
        if result["sha256"] != args.expect.lower():
            result["comparison"] = "mismatch"
            return result, 1
        result["comparison"] = "match"
    return result, 0


if __name__ == "__main__":
    class Parser(argparse.ArgumentParser):
        def error(self, message):
            self.exit(2, '{"status":"invalid_input"}\n')

    parser = Parser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="probe versions only")
    mode.add_argument("--owned", metavar="FILE", help="one authorized owned build")
    parser.add_argument("--rea", action="store_true", help="require the reviewed CLI")
    parser.add_argument("--expect", help="independent manifest SHA-256")
    report, code = main(parser.parse_args())
    print(json.dumps(report, sort_keys=True))
    sys.exit(code)
