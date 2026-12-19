# 10B.001 laptop replay

## Host

- Observed: Linux x86_64 host `GalaxyTabA9`
- Observed: `DISPLAY=:0`
- Observed: Intel Mesa Intel(R) HD Graphics 4400 (HSW GT2)
- Observed: native build `b820db30d80e690c9a2c93386ebfff835a00dc05`
- Observed: AppImage mounted form was blocked by FUSE socket setup:
  `fusermount: file descriptor 5 is not a socket, can't send fuse fd`
- Observed: `--appimage-extract` completed successfully; the extracted AppRun was launched with a disposable profile.

## Automated replay

- Passed: all three pinned package/checksum digests matched.
- Passed: workshop UI digest `5319ecf66bc6d504b97442b4c7d81365aad42bc566fd0271fd902a15c002f1c0` matched.
- Passed: candidate and native build IDs matched `b820db30d80e690c9a2c93386ebfff835a00dc05`.
- Passed: identity verification verdict was `verified`.
- Passed: moved archive install, alternate bytes, corruption refusal and rollback smoke completed.
- Private evidence: `/tmp/szm-10B.iV5wkiah`, including `identity.json`, `reinstall.log` and `checksums.txt`.

## Live UI replay

The following checks ran against the extracted AppImage executable through the embedded HTTP UI with `SZM_PLAYWRIGHT_BASE_URL=http://127.0.0.1:8000`.

### Mixed-unit project round trip

- Passed: `open-example.spec.ts` opened 100 mm and 10 mm content.
- Passed: the STEP fixture and served sample both SHA-256 to `469cef0c6f3aa8de66b481ce9cd7c20ace90c61b1f970d9fdf49200fb9bf7e8a`.
- Passed: save, move the metre-tagged cube by 50 mm, reopen in a fresh browser page, and preserve dimensions, units and stable IDs.
- Passed: cancelling an unsaved change and corrupt-sample recovery left the edited document unchanged or restored the original as specified.

### Gearbox

- Passed: `gearbox-study.spec.ts` confirmed 240 RPM at the initial setting, 360 RPM at 32 teeth, 180 RPM at 720 input RPM, and 57/38 N·m values from the displayed assumptions.
- Passed: invalid efficiency was rejected and restored operating results at 95%.
- Passed: save/reopen preserved the gearbox revision and stable ID.

## Explicit limitations

- The mounted `.AppImage` path was not used because FUSE setup rejected the mount; the extracted AppRun from the same verified AppImage was tested.
- The host hardware is Intel Mesa HSW GT2, not the final independent-hardware/paid-provider environment.
- NVIDIA live access and real supplier rights were not exercised and remain unavailable.
- External provider/service qualification is not inferred from offline fixtures.
- The final resource budget requires a separately measured laptop report on the named host; CI runner measurements remain runner-specific.

