# Demo media assets

This directory contains retained presentation/demo material, not application source or engineering-validation evidence.

- [`voiceover/`](voiceover/) holds the segmented and combined SZM Forge demo narration, its duration metadata, and the ffmpeg concat list.
- [`video/`](video/) holds the retained demo videos and a representative extracted frame.
- The source animated WebP referenced by the original conversion helper was not present in the repository. No claim is made that the checked-in video can be reproduced from the included frame alone.

The generators in [`../../scripts/media/`](../../scripts/media/) use repository-relative output defaults. Audio generation requires the optional `gTTS` package and `ffprobe`; video generation requires Pillow and ffmpeg/ffprobe, plus an operator-supplied source WebP. Review media provenance and third-party service terms before regenerating or redistributing it. Generated outputs should be reviewed before tracking new files.
