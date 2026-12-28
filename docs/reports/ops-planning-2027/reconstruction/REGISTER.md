# Annual technology and rights intake

307 evidence records cover 107 annual file pins, 115 discovery leads, 65 implementation reviews and 20 datasets. These are evidence records at different stages of review. They overlap by repository and sometimes by revision. The register grants no permission and adds zero dependencies.

## Rebuild offline

[Research handoff](https://github.com/Enigmaticzain/szm_forge/tree/694cb7d66c16deac635892aa600bacf23070368e/docs/engineering/research) supplies the pinned register, case table and measured comparisons. Keep that Git object and the [historical assessment](README.md) at `8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e` available locally. Run from the planning checkout.

```sh
r=docs/reports/ops-planning-2027/reconstruction
python3 -B "$r/register.py" --check
python3 -B "$r/test_register.py"
python3 -B "$r/register.py" --case W37-11
python3 -B "$r/register.py" --record SRC-0209
python3 -B "$r/register.py" --record DAT-0009
python3 -B "$r/register.py" --record lead/MOD-0008
python3 -B "$r/register.py" --export
```

[register.py](register.py) builds the full machine-readable view in memory. [intake.json](intake.json) stores the summary and SHA-256 of the canonical JSON. All lookups verify that digest. A missing object or changed selection stops the check. For an update, compare `--snapshot` with the tracked summary, review the inputs and changed rights with their owners, then replace the snapshot in the same review as the new pins. Never refresh the checksum solely to clear a failure.

## Locate evidence

| Key | Read first | Example boundary |
|---|---|---|
| U… | File, symbol, immutable URL, byte and notice hashes in `evidence.pin`. Read the comparison question, alternative and limits. | U070 uses SciPy 4b9e8594. Keep that assessment separate from SRC-0202 at 8c75ae75. |
| lead/… | Original origin, revision, reported terms and available screening. The 75 PR 120 inventory entries retain their probes. | lead/SRC-1002 preserves conflicting ccache notice selections. Inspect both. lead/SRC-1009 remains discovery even though SRC-1009 has an implementation review. |
| SRC-… | Source and blob, test and documentation references where present, reviewed method, restrictions, commercial assessment and obligations. Eight legacy entries retain the original evidence in `record`. | SRC-0003 concerns registry code. The supplier bearing remains DAT-0009. Neither SRC-0003 nor SRC-1104 has a direct annual implementation selection. |
| DAT-… | Dataset rights, original source or local fixture, validity limits and asset evidence where available. | Check DAT-0015 and all linked mesh dependencies separately. |
| W… | All ten worker IDs, planned method, expected result, rejection case, coverage row and earlier hold. Prefer an explicit case module over the repository default for that case. | W37-11 uses Inertia.mo with EXP-0251. W14-01 records a pivoted solve with zero normalized residual on the supplied input. |

The 1,040 cases retain 395 partial selections, 623 gaps, 12 candidates and ten holds. Keep the earlier 81 quarantines scoped to their withdrawn comparisons. A newer candidate cannot authorize an older selection. There are eight explicit module bindings and 23 measured comparisons from the pinned science run. Its command and environment fingerprints are in `science_run`. These observations are bounded to the recorded inputs. Reproduce the applicable calculation independently on the receiving revision.

Each record lists missing review fields. For example, 204 records lack dependency information and 213 lack hardware information in the joined fields. The check distinguishes field presence from technical sufficiency. An installation note alone cannot establish installed bytes, transitive closure, supported OS versions or present advisory status. File inspection costs and reported weight sizes have different scopes. Before proposing reuse, record a clean installation by platform, archive and installed sizes, complete dependency inventory, security review, target measurements, independent control and rollback. Preserve unknowns and discovery-only status where primary evidence is unavailable.

## Rights and redistribution

3,070 action decisions preserve 3,067 holds and three commercial incompatibilities. [Acquisition rules](../../../engineering/annual/ACQUISITION.md) require separate review of viewing, downloading, modifying, local use, commercial use, redistribution, export, conversion, training and derived datasets. Each action is denied at this intake boundary. A hold concerns new use under this plan. Existing authorized local fixtures retain their original scope.

Commercial incompatibilities apply to lead/MOD-0008, lead/SRC-1064 and lead/SRC-1065. No permissive code notice extends to associated weights, training data, textures, supplier payloads or linked files by inference. For each item in the dependency closure preserve author, scope, terms URL and hash, exact revision, notice and attribution text, change disclosure, conditions for modification and redistribution, reviewer and review date. Apply the strictest applicable decision. Keep the supplier entry link-only until authorized. Record a new reviewed decision separately before changing any hold.

The offline checks validate references, coverage, decision completeness and drift. They neither redownload assets nor establish current upstream rights. Product enforcement and independent owner approval remain separate.

## Resolve a work order

Run `python3 -B docs/reports/ops-planning-2027/reconstruction/resolve.py --case 436.011` for the rotor. The resolver returns the effective source, version, file URL, symbol and rights hold for each comparator, as well as Forge host and adapter hashes, skill step and rejection condition for every stage. The original Inertia.mo module overrides its repository's default example. A null test link on an older lead means no separate upstream test pin. Compare the original observation before proposing use.

With full main, 12B, #234 and the two research revisions above, run `resolve.py --check` and `test_resolve.py` with Python 3.12 from this directory. [The counts](locations.json) refer to 1,040 cases, with a checked local implementation entry for every stage. The 348 specialist source uses occur in 320 cases. Another 720 have no named specialist implementation. The 258 annual file comparisons overlap these groups. These counts establish where to inspect and which comparison to reject. They grant no implementation suitability, test pass on a future product or right to reuse.
