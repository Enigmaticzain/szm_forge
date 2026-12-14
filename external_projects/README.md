# Optional external project aliases

This directory provides stable, no-space alias names for selected source trees stored under `codes/`. The symlinks preserve the original vendor/example trees in place; they do not copy, install, pin, or certify those projects. Package-specific licensing and version metadata remain with each target. See [`codes/README.md`](../codes/README.md) and [`external/README.md`](../external/README.md).

| Alias | Expected relative target | Source tree |
|---|---|---|
| `bullet3` | `../codes/code 4` | `codes/code 4/` (Bullet3) |
| `sofa` | `../codes/code 5` | `codes/code 5/` (SOFA) |
| `simpylc` | `../codes/code 6` | `codes/code 6/` (SimPyLC) |
| `freecad` | `../codes/code 7` | `codes/code 7/` (FreeCAD) |
| `calculix_examples` | `../codes/code 8` | `codes/code 8/` (CalculiX example inputs) |

The source directories have spaces in their names; the alias names do not. Shell commands that use the original `codes/code N` paths must quote them. Optional dependencies and example data are not required or validated by the default application build.

## Optional examples

```bash
# Bullet3 source tree, only for an approved optional build configuration:
cmake -S external_projects/bullet3 -B /tmp/szm-bullet-build

# SimPyLC development install, only in an isolated Python environment:
pip install -e external_projects/simpylc
```

SOFA and FreeCAD have their own upstream build guides under their alias targets. The CalculiX example directory is indexed and staged by `src/FEA/CalculiXPipeline.cpp`; running an example requires an independently installed and validated solver/toolchain. Read the upstream license and instructions before use.

Check alias targets with:

```bash
bash scripts/verify_imported_code_layout.sh
```

That script checks link target names and their existence, not whether an optional library builds or is suitable for a given engineering workflow.
