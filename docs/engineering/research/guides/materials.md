# Materials · Preserve the conditions behind each value

**Use EIL-MAT-001 for a thermal reference only.** The [Cantera species entry](https://github.com/Cantera/cantera/blob/4a8358eb80cfeb50474386b5f9ec0b3a83519889/data/graphite.yaml#L20-L42) specifies C(gr), a stoichiometric model. Its NASA7 fit gives a specific heat at constant pressure of 715.32491345 J/(kg·K) at 300 K and 101325 Pa in EXP-0001. The two polynomial intervals meet at 1000 K. The 200–5000 K fit limits apply to heat capacity. The separate constant-volume assumption of 2.16 g/cm³ converts to 2160 kg/m³ and has no stated measured range. Neither result establishes a manufactured grade, physical stability throughout that interval, stiffness or strength.

Follow [MAT-0001 and REF-0001](../registry/resources.json) to the [source bibliography](https://github.com/Cantera/cantera/blob/4a8358eb80cfeb50474386b5f9ec0b3a83519889/data/graphite.yaml#L1-L13). It cites NASA SP-273 and TM-4513. Independent verification of the coefficient lineage and data permissions remains open. Preserve the [software notices and conditions](https://github.com/Cantera/cantera/blob/4a8358eb80cfeb50474386b5f9ec0b3a83519889/License.txt) and review data rights separately. Keep the installed file local. The audit emits a derived point and reference without copying the coefficient table.

## Proposed research observation

[material_check.py](material_check.py) emits one JSON point under `point` and an explicit `missing` list. Keep one observation per property, state, specimen or model and source revision. A null field means unavailable. This proposal carries no authority to update the material register, a component, solver inputs or the architecture manifest.

| Fields | Representation and review rule |
|---|---|
| `identity`, `composition` | Exact source symbol and composition with basis. C:1 is an atom count. Record alloy fractions with their stated mass or atomic basis and tolerances before comparison. |
| `specification`, `grade`, `process` | Revision-qualified specification and exact grade strings, ordered list of processing steps. Preserve product form, lot, heat treatment, hold temperature and time, cooling method and surface condition when known. Never infer a heat from a trade name. |
| `property`, `value`, `unit`, `method` | Scalar finite result, explicit unit and test method with edition or model with version. Retain the original value, unit and conversion record for measured imports. This probe supports positive mass-specific heat capacity only. |
| `temperature_K`, `fit_K`, `pressure_Pa`, `environment`, `direction` | Absolute state, ordered inclusive fit endpoints, absolute pressure, medium and specimen axis with frame. A model lacking an orientation supplies no evidence of isotropy. Store any tensor separately with its basis. |
| `uncertainty`, `confidence` | Preserve uncertainty magnitude, units, interval convention and coverage where documented. Use evidence labels such as “replayed fit”. Unknown uncertainty cannot justify an allowable or a statistical weight. |
| `reference`, `source`, `revision`, `software_license`, `data_license` | Stable research ID, commit URL with locator, installed file Git blob and distinct software and data terms. Require a separate reviewer decision per source, revision, data terms and intended use. |

## Compare without substituting

1. Capture provenance first. Quarantine a changed file, ambiguous unit or unspecified basis. Review rights to access, compare, train and redistribute independently. A successful replay only demonstrates a calculation.
2. Normalize explicit units and check the property domain before comparing. The probe compares pre-normalized states exactly. A 300 K point cannot stand in for 310 K even within a valid fit. Evaluate the model afresh at the requested state and preserve that observation separately.
3. Compare exact grade, processing sequence, specification, direction and environment. Unknown values on both sides still block comparison. Keep mismatches separate. Any proposed equivalence needs a documented engineering rationale and a new review outside this probe. It performs no averaging, curve stitching or material selection.
4. Preserve [Forge snapshot semantics](../../../../cad_service/material_trace.py). The register revision identifies the local table. Its upstream density source revision remains null. An unknown ID stays unknown, a known typical density stays unverified, and a differing explicit density stays an assumption. [Document creation and update](../../../../cad_service/documents.py) retain snapshots. Recheck downstream mass after a revision. Leave beam properties unresolved under the [architecture review](../manifest.json).

## Reproduce

From the repository root in the [research environment](../README.md), with Git available, run

```sh
python -B -m docs.engineering.research.guides.material_check
python -B -m pytest -q -p no:cacheprovider docs/engineering/research/checks.py -k graphite
python -B -m pytest -q -p no:cacheprovider tests/test_traceable_materials.py
```

The replay matched blob `a5855eb50f0be350e0fbf30a0bd0a3644965bc19` and the expected heat capacity within 0.000001 J/(kg·K). It blocked comparison on specification, grade, process, direction, environment and rights. Uncertainty also remains unknown. One artificial matching fixture passed and 12 variants were blocked, including reversed process order, missing or incompatible grade, wrong temperature, changed revision and wrong unit. The fixture represents no physical material or permission. All four graphite checks and six Forge material tests passed. The probe accepts trusted, normalized inputs only. It is unsuitable as an arbitrary file parser or an approval mechanism.
