# Geometry trials · Volume, clearance and source identity

[Source and dependency evidence](src.json) · [Cases](cases.json) · [Runner](run.py) · [Portable skill](../../skills/solid-oracle/SKILL.md)

**Use the existing mesh path for previews with explicit error reporting.** In this through-bore fixture the service is watertight, yet misses the analytical volume by 0.612907 mm³. Refining the cutter reduces this discrepancy. This comparison does not establish a general minimum segment count.

## Reproduce offline

From the repository root use the isolated [research dependencies](../../requirements.txt) with Python 3.12 on Linux x86-64. This environment has OCP for an independent control and no CadQuery, which selects the existing mesh fallback. The FastAPI client runs in process. The OCCT writer writes a new box in a disposable directory. No download, physical device or production record is needed.

```sh
python -B -m docs.engineering.research.trials.run EXP-0201
python -B -m docs.engineering.research.trials.run EXP-0202
python -B -m docs.engineering.research.trials.run EXP-0203
python -B -m pytest -q -p no:cacheprovider \
  tests/test_step_two_pass.py::TestFixtureProvenance \
  tests/test_step_two_pass.py::TestTwoPassTransfer::test_pass_zero_exact_fixture \
  tests/test_step_two_pass.py::TestTwoPassTransfer::test_import_export_again_is_byte_identical \
  tests/test_cad_service_contract.py::CadServiceContractTests::test_boolean_difference_is_computed_by_selected_kernel \
  tests/test_cad_service_contract.py::CadServiceContractTests::test_assembly_clash_distinguishes_clearance_contact_and_interference
```

The seven selected repository tests passed with one Starlette test-client deprecation warning. Compare fresh trials to the formulas and thresholds in cases.json. Preserve absolute error, units, source revision, kernel, launched command and rejected controls. Timings from a traced process are for reproducibility only.

## PRT-0201 · Mesh service through cut

In [cad_service/main.py](../../../../../cad_service/main.py), mass_properties_route delegates to _measure_spec. Its mesh branch builds a cylinder with 64 sections. The Boolean cut reaches trimesh.boolean.difference with engine set to manifold. The service returns 35,618.9094 mm³, a centered mass point, a watertight flag, exact=false and no valid volumetric FEA mesh. A zero-radius input returned 422. The direct Manifold comparison shares the same Boolean backend. Independent references come from the mathematical polygon area, the circular area and the closed-solid OCCT readback of the [owned STEP plate](../../../../../tests/fixtures/step_replay/manifest.json).

The analytic volume is 35,618.296492589 mm³. The STEP solid agrees within 10⁻⁶ mm³. Its origin is the lower corner of the blank. For a centered service model, shift the reference centroid by (−50, −30, −3) mm before comparison.

| Cutter sides | Direct volume (mm³) | Absolute error to circle (mm³) |
|---:|---:|---:|
| 64 | 35,618.909358 | 0.612866 |
| 128 | 35,618.449764 | 0.153272 |
| 256 | 35,618.334814 | 0.038321 |
| 512 | 35,618.306073 | 0.009581 |
| 1024 | 35,618.298888 | 0.002395 |

For radius r, material removed equals thickness times the inscribed polygon area nr² sin(2π/n)/2. This explains the direction of the bias. The service matches the 64-sided direct volume within its reporting precision. The 0.01 mm³ acceptance threshold belongs to this example, separate from the display budget. Numerical agreement cannot confer exact B-rep status.

## EXP-0202 · Bounded distance

Replayed the published [unit-cube intersection](https://github.com/elalish/manifold/blob/32271a1a999ce721ffaf5ab10e9746ceeb696547/test/boolean_test.cpp#L198-L209) through the Python binding. The overlap was 0.5 mm³ in the local length convention. In the Forge interference route, two parallel 100 × 60 × 6 mm boxes separated by 99 mm along X overlap by 360 mm³. At 100 mm contact gives zero overlap and zero gap. At 101 mm the gap is 1 mm. At 103 mm the 2 mm search returns null, even though the fixture geometry gives a 3 mm gap. Keep that response unresolved. An isolated open triangle failed Manifold's input check. This negative control tests the binding directly. The route's classification threshold and rounded response need additional tests for near tangencies.

## PRT-0203 · Independent STEP witness

The [architecture prototype](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/experimental/core_engineering/geometry.py) defines an exact STEP sidecar. This experiment uses a real [Forge definition](../../../../../cad_service/part_contract.py), matching sidecar fields, an isolated OCCT writer and the [independent Forge test reader](../../../../../tests/test_step_two_pass.py). It never imports the other branch. The reader reconstructed one shell, one solid, six planar faces, twelve edges and eight vertices. The volume was 1,999.9999999999995 mm³ for a 100 × 10 × 2 mm box. The analytical product and a 10⁻⁶ mm³ bound give a separate acceptance criterion for this fixture.

The control refused a stale revision, triangulated representation, wrong digest and a metre-unit payload carrying a valid new digest. Retain source identity, shape revision, unit and frame separately. A digest establishes byte identity only. The specialized reader cannot qualify general STEP assemblies or arbitrary curved topology. The owner still needs to test the full PR 157 exchange path and re-export behavior.

## Source and rights boundary

[Manifold 3.5.5](https://github.com/elalish/manifold/tree/32271a1a999ce721ffaf5ab10e9746ceeb696547) is the [existing service pin](../../../../../cad_service/requirements.txt). Inspected the [binding operators](https://github.com/elalish/manifold/blob/32271a1a999ce721ffaf5ab10e9746ceeb696547/bindings/python/manifold3d.cpp#L243-L245), [intersection routine](https://github.com/elalish/manifold/blob/32271a1a999ce721ffaf5ab10e9746ceeb696547/src/boolean3.cpp#L496) and [signed volume accumulation](https://github.com/elalish/manifold/blob/32271a1a999ce721ffaf5ab10e9746ceeb696547/src/properties.cpp#L265-L294). Source hashes are pinned Git blobs. The release wheel SHA-256 comes from [package metadata](https://pypi.org/pypi/manifold3d/3.5.5/json). The runner checks six reviewed installed members, including the native extension, against SHA-256. Other platforms need a separate reviewed wheel. File identity alone cannot establish a reproducible build or clear distribution.

The binding depends on NumPy, with native ELF dependencies on pthread, dl, stdc++, m, gcc_s, libc and the Linux loader on this machine. Static components may not appear in that list. Review bundled parallel runtime and transitive notices before release. The Forge service test adds trimesh, FastAPI, its test client, HTTPX and their dependencies. The exact comparison uses the separate OCCT wheel and the independent reader imports pytest. Follow the [Apache-2.0 conditions](https://github.com/elalish/manifold/blob/32271a1a999ce721ffaf5ab10e9746ceeb696547/LICENSE), preserve notices and re-evaluate native licensing and patent obligations for any redistribution. R4 is scoped to the demonstrated Manifold service comparison. The analytical results do not imply physical or manufacturing qualification.
