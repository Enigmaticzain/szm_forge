# Driven spur gear placement

**PARTIAL · 2027-01-02 · [draft #259](https://github.com/Enigmaticzain/szm_forge/pull/259).** The branch fixes newly generated solids. Two shared changes are proposals only. Until integrated, a saved gear can still look current after regeneration rules change, and GET /cad/standard-parts still advertises zero interference. Do not use this draft to validate clearance.

## Reproduce offline

From the PR root with Git history and a Python 3.12 mesh environment containing `cad_service/requirements-mesh-test.txt` and pytest, run

```sh
python3 -B docs/reports/ops-gear-placement/compare.py ../gear-placement.svg
```

The script checks the digest of the reviewed main builder before importing it in a temporary directory. It uses local Git objects, prints axes, convergence, mid-plane comparisons and elapsed seconds, and writes a standalone drawing. The two upper views share scale and phase. The lower 1 mm windows show individual contact sites. Red shows the Boolean intersection, with whole-section areas below. No mesh dumps are needed. Use normal Python with assertions enabled.

## What changed

The POST /cad/standard-part route filters catalogue parameters, builds GearPairSpec and calls build_standard → build_gear_pair → _gear_mesh → gear_polygon → _extrude. CAD measurements and exports rebuild from the authored spec. The separate UI shaft model is a useful signed-ratio check only. Its schematic teeth never enter this measurement.

For parallel +Z axes and unshifted external spur gears, pitch radii are mz/2. At m = 2 mm, z = 20 and 60, α = 20°, face 10 mm, zero bores, no keys or backlash, the pitch point is (20, 0) and the shafts are (0, 0) and (80, 0) mm. Column vectors put translation in the last column. R T maps the origin to 80(cos 3°, sin 3°) = (79.890362780, 4.186876499) mm. Metadata and the measured norm both say 80. The axis misses by 4.188311729 mm and the pitch point lies in both sections. T R leaves the driven axis at (80, 0) mm.

Tooth zero lies on +X. A gap must face −X, so the driven tooth direction is π − π/z₂ modulo 2π/z₂. This is a half pitch for even wheels, zero for odd. Retain the existing half-backlash offset b/(2r₂) and split total circumferential backlash equally across the two tooth thicknesses. No increase in spacing. Equal and opposite pitch travel requires r₁Δθ₁ + r₂Δθ₂ = 0. Thus Δθ₂ = −Δθ₁ z₁/z₂. With these counts +90° gives −30° and +1200 rpm gives −400 rpm under ideal rolling alone.

**Second cause.** Moving only the old wheel onto the correct shaft leaves overlap. The old start radius was 1.0005 times the larger of base and root radii. Extra angular padding flared the root into the approaching tip. The new flank begins at max(base, root), with a radial extension below the base. Tip radii, pitch thickness, addendum, dedendum and flank sample count are preserved. No cutter fillet or generated undercut is simulated.

## Measured evidence

Fixture GP-20. Upper cap triangles from each closed positive-volume body are unioned in XY, retaining bore and keyway holes. Section area × width matches volume within 1e−10 relative. The axis comes from the enclosing tip circle, independent of mass distribution. Tests check Z limits ±5 mm, tip-group counts, phase modulo pitch and tooth thickness from the unwound tip arc at three angles. The keyed 20/59 case distinguishes 10 and 16 mm bores. The 1e−9 mm absolute axis/thickness and 1e−10 rad phase bounds allow roundoff well above double precision at this scale and far below an incorrect tooth or shaft offset.

Peak intersection in mm² over one pinion pitch [0°, 18°). Each nested grid doubles the previous one. 512 includes the 256 half-steps. The last column probes ±1 grid step around a largest sample at 1/16-step spacing. Angles refer to positive driver motion. Ties may occur.

| Bodies | 64 | 128 | 256 | 512 | Refined peak at phase |
|---|---:|---:|---:|---:|---|
| Original 20/60 | 15.977104 | 15.977480 | 15.977480 | 15.977480 | 15.97748403 at 1.841309° |
| Translation corrected only | .01613777 | .01614425 | .01614740 | .01614741 | .01614780 at 14.712891° |
| Original 20/59 | .01599480 | .01600068 | .01600413 | .01600413 | .01600447 at 14.710693° |
| Corrected 20/60 and 20/59, each b = 0 and 0.1 mm | 0 | 0 | 0 | 0 | 0 throughout the samples |
| Corrected 20/60, m = 1 mm, b = 0 | 0 | 0 | 0 | 0 | 0 throughout the samples |
| Radial approximation 20/12 | .000164382 | .000164382 | .000164382 | .000164382 | .000164382 at 9° |

Theoretical bottom allowance is 1.25m − m = **0.5 mm** for m = 2. POST returns this as theoretical_clearance_mm, retains the spec and ratio, and adds clearance_verified = false. No sweep runs in the endpoint. The sampled area is a regression observation. Continuous clearance and exact tooth contact remain unverified.

- **Numerics.** The archived 1e−10 mm² cutoff is retained for these well-scaled polygon fixtures. At a 150 mm coordinate scale one double-precision rounding step times that scale is about 4e−12 mm². This is an order-of-magnitude check, not an error bound for polygon overlay. All nominal maxima were exactly zero, so a strict zero-area check gives the same decision. The smallest interfering control exceeds the cutoff by over a million times. Restoring R T on a disposable copy gives over 10 mm². A translated control at 90 mm exceeds the sum of tip radii and gives zero.
- **Independent check.** Manifold Mesh64 slices at Z = 0 with its own rotations and cross-section Boolean at 0°, 4.5° and the refined peak agree within 5.52e−9 mm². Its independent 1e−6 mm² comparison gate allows contour rounding while resolving the smallest observed failure by >160×. It cannot independently resolve 1e−10 mm². The 1e−6 historical EXP-0231 anchor tolerance likewise applies only to reproducing the old figures.
- **Sensitivity.** With 12/24/48 samples per flank, nominal peak area stayed zero but the 20/60 at-rest polygon distance fell from .00029135 to .00024573 to .00005787 mm. Chords can hide contact. The 20/12 peak rose from .00016438 to .00021154 to .00024171 mm². Its magnitude has not converged. The rack screen z sin²α < 2 flags the 12-tooth wheel. Even a positive at-rest distance misses this failure. A cutter-aware profile needs separate work. No strength, load, friction, manufacture or certification inference follows.
- Clean mesh replay took 17.05 s for all diagrams and numerical cases on the shared Linux host, including refinement, excluding interpreter imports. Runtime varies with concurrent tests. No UI, hardware or exact-kernel qualification.

## Cache boundary and integrator replay

The direct build changed single-gear volume from 14874.6694 to 14710.7173 mm³ and nested pair volume from 124919.775275 to 124776.271333 mm³. Old fingerprints nevertheless matched and both summary stamps stayed current. Replaying the actual old STL bytes into the in-memory export cache returned HIT and the old 4.1868763 mm Y offset. Restart normally clears that byte cache. Persisted evidence survives restart.

[cache.patch](cache.patch) proposes a generator version in geometry fingerprints, mesh/measurement stamps and export identity for gear-containing specs. [catalogue.patch](catalogue.patch) corrects the separate GET label. The proposed combination marked both old results stale, returned MISS then HIT for rebuilt meshes, restored Y = 0 and kept the 20000 mm³ box current with identical bytes and HIT. The test reopens the document store, preserves authored revision 1 and checks the refreshed results. Neither patch is applied in product code here.

Use disposable worktrees, the same Python environment and an empty scratch directory. Run from the candidate root. Inspect both patches first. The unpatched check must exit 1 naming gear and assembly.

```sh
D=$(mktemp -d)
P="$PWD/docs/reports/ops-gear-placement"
git worktree add --detach "$D/old" 1a52b386e68365b6eeba50cd82beb95276691b5b
git worktree add --detach "$D/test" HEAD
(cd "$D/old" && python3 -B "$P/cache_probe.py" seed "$D/seed")
cp -R "$D/seed" "$D/stale"
(cd "$D/test" && python3 -B "$P/cache_probe.py" check "$D/stale")
(cd "$D/test" && git apply --check "$P/cache.patch" "$P/catalogue.patch" && git apply "$P/cache.patch" "$P/catalogue.patch" && python3 -B "$P/cache_probe.py" check "$D/seed")
```

The CAD integrator must review both shared changes, recheck ownership, replay the combined tree on current main and obtain independent review of that exact new SHA. Preserve document history and invalidate dependent outputs again on rollback. No merger or migration is authorized here.

## Provenance and handoff

- **Base and ownership.** Full main ancestry, sparse files excluding vendored codes/ as in the security workflow. Initial fd7b0af6e0d18a51817e7f49275c2eb738b3c6b3 and published branch point 1a52b386e68365b6eeba50cd82beb95276691b5b after #258 both have builder blob 86a56e8728514c6e7e9a29e415375f39b47ed534. The original R T is already present at 5c3f6313c7b9f62d30f57ee972db5c5d3c1e539e. Live board, claims, issues, open and closed PRs, branches and prior returns identified no other active gear writer. 12.002 and 21.001 are earlier returns. Scheduled 14.001 and 15.001 share the file but have no active claim on it. This draft is the maintenance claim under TRANSFERABLE_ASSIGNMENTS. No numbered reservation or stage launch.
- **Ancestry.** Verified PR refs. #157 at 0b025df5bba1f5231579585f610ba5debab4b39b is an ancestor with a kinematic fixture. #160 at 18867c4aeb29e6c5cf91f1c3c017e1b2154c5723 merged to work, not main. #253 closed on that same tip. Its 16 unresolved threads concern other files and remain with that stack's owners. No outstanding gear thread on #160 or #234. #234 closed unmerged at 20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98, matching archive/2026-12-31/fix/core-integration-2027. Neither repair head is an ancestor of the base. The stable standard_parts.py patch ID against respective main merge bases is 5172f289635feb63e5a2fda964ba7ec62db73153 on both. Same historical test blob f288ed9332088731567faab4d65369ae4c4042b6. Its gear tests inspired the sweep, but symmetric mass centres and substituted fingerprints alone cannot check keyed axes or actual cache hits.
- **Reuse.** Saniya Hasnani's Forge change 62ea0caa098a2fac76b738213e3d21844bb5dceb via 78514e0ec454ca2fb76e0b6284cf152628b6fa85. Recovered only gear_polygon, gear_metadata, build_gear and build_gear_pair in cad_service/standard_parts.py. Owner-directed in-project reuse, no root license grant found for external redistribution. The catalogue proposal is the separate remaining hunk from that source. No sketch, architecture or unrelated repair changes. New tests, independent cache replay and selective shared patch. REA inapplicable to this source-level defect.
- **Experiment.** #158 at 801bf36b86515243906c2b69841bfa2b20013f2d, docs/engineering/research/trials/mechanics/{cases.json,run.py}, EXP-0231. Read only. The three 64-station values above reproduce its historical controls. Main advanced to 76be42d54cd29f91577619ed0ea250ae5970c87e (#256, research only). Replayed the product diff and proposals on that tree. Its lookup.py has no maintenance ID (exit 2). Direct profiles.identify for EXP-0231 gives historical-interference on main, unqualified on the scoped change and fixed-placement with the catalogue hunk (standard_parts.py blob d0415fe9efb5502e98fdd84938f4b00d3285ae57). This is source identification, not a full research-suite replay. No profile records changed.
- **Independent reference.** KHK [§4.1 Table 4.1](https://khkgears.net/new/gear_knowledge/gear_technical_reference/calculation_gear_dimensions.html) and [§3.5](https://khkgears.net/new/gear_knowledge/gear_technical_reference/involute_gear_profile.html), retrieved 2027-01-02, SHA-256 ca9d5b6ba790b598c6134d833915e0e24ab38c70d93bf738072fb05ca4d2f8c5 and 883acc3bbdbc3edb8ca38e2a23a4decfde1cb4b93cc8f99d45d278cebc75aaa0. Standard unshifted spur dimensions and undercut context only. The continuous rack inequality is conservative near 17 teeth. Copyright KHK, no tables or figures copied. REUSE.md lists cq_gears SpurGear at e73874cf17a25447a99b1e7c22a4d5af38560e9c (Apache-2.0). Different backlash convention and a separate CAD dependency, no code used.
- **Supported APIs.** CPython 3.12.14, pytest 9.2.0, FastAPI 0.168.5, httpx2 2.18.2. trimesh 5.2.6 (MIT, transformations.py carries BSD-3-Clause terms) for extrude_polygon, rotation_matrix, translation_matrix, apply_transform and split. NumPy 2.4.6 for sampling. Shapely 2.2.0 (BSD-3-Clause, GEOS LGPL) for union_all, minimum_bounding_circle, affine motion and intersection. Manifold3D 3.5.5 (Apache-2.0) for Mesh64 and slice. Use installed APIs only. No third-party sources, binaries or reference assets bundled.
- **Review priorities.** High risk of stale geometry in stored results until the shared patch lands. Medium risk of misreading the catalogue claim and treating a coarse model as a clearance test. Retain the failures, do not promote, and review any new SHA. See [return.json](return.json) for commands and disposition.
