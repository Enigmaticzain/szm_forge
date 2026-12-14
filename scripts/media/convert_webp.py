#!/usr/bin/env python3
"""Convert an operator-provided animated WebP and narration into an MP4 demo."""

import argparse
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_AUDIO = PROJECT_ROOT / "assets" / "demo-media" / "voiceover" / "voiceover_full.mp3"
DEFAULT_OUTPUT = PROJECT_ROOT / "assets" / "demo-media" / "video" / "generated-demo.mp4"
DEFAULT_FRAMES = PROJECT_ROOT / "assets" / "demo-media" / "video" / "frames" / "generated"


def media_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    duration = float(result.stdout.strip())
    if duration <= 0:
        raise ValueError(f"Audio duration must be positive: {path}")
    return duration


def extract_frames(source: Path, frames_dir: Path) -> int:
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Pillow is required to extract WebP frames; install it in the selected environment.") from exc

    frames_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image:
        frame_count = 0
        try:
            while True:
                image.seek(frame_count)
                image.convert("RGB").save(frames_dir / f"frame_{frame_count:05d}.jpg")
                frame_count += 1
        except EOFError:
            return frame_count


def build_demo(
    source: Path,
    audio: Path,
    output: Path,
    frames_parent: Optional[Path] = None,
) -> Path:
    if not source.is_file():
        raise FileNotFoundError(f"Animated WebP not found: {source}")
    if not audio.is_file():
        raise FileNotFoundError(f"Narration audio not found: {audio}")

    duration = media_duration(audio)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary_parent = frames_parent or output.parent
    temporary_parent.mkdir(parents=True, exist_ok=True)

    # Keep extracted frames and the silent intermediate isolated to this run;
    # stale frames from an earlier animation can never leak into the output.
    with tempfile.TemporaryDirectory(prefix="szm-forge-video-", dir=str(temporary_parent)) as temp_dir:
        frames_dir = Path(temp_dir) / "frames"
        frame_count = extract_frames(source, frames_dir)
        if frame_count == 0:
            raise ValueError(f"No frames found in animated WebP: {source}")

        silent_video = Path(temp_dir) / "silent.mp4"
        framerate = frame_count / duration
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                f"{framerate:.8f}",
                "-i",
                str(frames_dir / "frame_%05d.jpg"),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(silent_video),
            ],
            check=True,
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(silent_video),
                "-i",
                str(audio),
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-shortest",
                str(output),
            ],
            check=True,
        )
    return output


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_webp", type=Path, help="operator-provided animated WebP input")
    parser.add_argument("--audio", type=Path, default=DEFAULT_AUDIO, help="narration MP3")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="generated MP4 path")
    parser.add_argument(
        "--frames-dir",
        type=Path,
        default=DEFAULT_FRAMES,
        help="temporary parent directory for this run's extracted frames (removed afterward)",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = parse_args(argv)
    output = build_demo(args.source_webp, args.audio, args.output, args.frames_dir)
    print(f"Generated demo video: {output}")


if __name__ == "__main__":
    main()
