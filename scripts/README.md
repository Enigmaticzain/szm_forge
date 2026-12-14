# Repository scripts

This directory contains maintained, repository-scoped developer and validation tools. Run commands from the repository root unless their help says otherwise. Optional tools (Python packages, CMake, Node.js, media codecs, submodules) are not installed implicitly; check prerequisites before invoking them.

| Area | Contents | Notes |
|---|---|---|
| Repository checks | [`forge_dev.py`](forge_dev.py), [`test_forge_dev.py`](test_forge_dev.py), [`verify_imported_code_layout.sh`](verify_imported_code_layout.sh), [`verify_stack.py`](verify_stack.py) | Read each tool's `--help`; validation is scoped to its documented checks. |
| Application / engineering validation | [`verify_plan04_physics.py`](verify_plan04_physics.py), [`verify_cad_fea_pipeline.py`](verify_cad_fea_pipeline.py), [`test_cad_ui_headless.sh`](test_cad_ui_headless.sh), [`test_ecs.sh`](test_ecs.sh), [`smoke_desktop_linux.sh`](smoke_desktop_linux.sh) | Follow the validation and handoff guide; a focused check is not a full product pass. |
| Development services | [`dev_server.py`](dev_server.py) | Dependency-free local status/health service; start with `python3 scripts/dev_server.py --help`. |
| Packaging, setup, and CI | `package_*`, `install_stack.sh`, `setup_agent_resources.sh`, `run_ci_checks.sh` | Inspect options and external effects before running. |
| Media utilities | [`media/`](media/) | Optional media-generation/conversion tooling; outputs are rooted under `assets/demo-media/` by default. |
| Diagnostics | [`diagnostics/`](diagnostics/) | Narrow source-inspection utilities, not application tests. |
| Archived helpers | [`archive/`](archive/) | Retained, unmaintained root-era scripts. They are not CI entry points and should not be assumed safe or current. |
| Imported bundle utilities | [`analyze_code_bundles.py`](analyze_code_bundles.py), [`integrate_code_bundles.py`](integrate_code_bundles.py) | Read-only/dry-run by default. Their historical inputs are under [`docs/history/imported_code/`](../docs/history/imported_code/); integration requires an explicit `--write`. |

Application tests remain under [`../tests/`](../tests/) and service-specific test trees. The canonical local workflow and dependency notes are in [`../docs/development/QUICKSTART.md`](../docs/development/QUICKSTART.md) and [`../docs/development/VALIDATION_AND_HANDOFF.md`](../docs/development/VALIDATION_AND_HANDOFF.md).
