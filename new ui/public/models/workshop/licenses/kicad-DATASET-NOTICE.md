# KiCad electronics dataset attribution

The electronics selection in this library is based on
[codepawl/kicad-3d-glb](https://huggingface.co/datasets/codepawl/kicad-3d-glb), which identifies its source
as KiCad's `kicad-packages3D` library at revision
`706ebf838bc436fbfd8ff19ad9da44e89574bc11`.

- Original model authors: **KiCad librarians and contributors**.
- Dataset curation and GLB conversion: **CodePawl**.
- License: **Creative Commons Attribution-ShareAlike 4.0 International
  (CC-BY-SA-4.0)**, <https://creativecommons.org/licenses/by-sa/4.0/>.
- The complete KiCad library license and redistribution exception are retained
  in `kicad-LICENSE.md` beside this notice.

The GLB files shipped here are **not copied from the Hugging Face dataset**.
They were rebuilt locally from the corresponding KiCad STEP sources in the
pinned GitHub mirror `fernd4wg/kicad-packages3D` at revision
`15b3a0260d3d28a5562ca25910c3bd6b0eb8e67e`, using OpenCascade through
`occt-import-js`. Conversion rotates KiCad's Z-up millimetres to Y-up
millimetres, centers X/Z and grounds Y. Each GLB and its manifest entry retain
the source SHA-256, output SHA-256, source path, license and dataset provenance.

This electronics collection remains licensed under CC-BY-SA-4.0. The KiCad
license exception for electronic designs is reproduced in `kicad-LICENSE.md`;
it does not remove the attribution and share-alike requirements for
redistribution of this model collection itself.
