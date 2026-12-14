#!/usr/bin/env python3
"""Generate segmented demo narration into assets/demo-media/voiceover/."""

import json
import subprocess
from pathlib import Path

from gtts import gTTS

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "assets" / "demo-media" / "voiceover"

SCRIPT_PARTS = (
    {
        "id": "intro",
        "text": "As a mechanical engineering student, I realized that building and testing a machine requires physical components, tools, space, time, and money. I wanted to know: what if we could experiment with machines virtually before building them? This is SZM Forge, an AI-powered engineering environment I'm building to bring design, simulation, analysis, and intelligent engineering workflows together.",
    },
    {
        "id": "cad",
        "text": "Here, we can design components directly in the browser, instantly interacting with 3D primitives and adjusting their parameters in real-time.",
    },
    {
        "id": "sim",
        "text": "We can then test these components using our built-in simulation engine, visualizing stress, heat flux, and boundary conditions instantly.",
    },
    {
        "id": "ai",
        "text": "And with the SZM AI Assistant, we can even generate complex designs, like a new motor, simply by asking for it. The AI understands our engineering context and creates the necessary parameters.",
    },
    {
        "id": "dt",
        "text": "This is still a prototype, but the goal is to make engineering experimentation more accessible. Instead of immediately spending physical resources on an idea, engineers could design, test, analyze, and improve it virtually first.",
    },
)


def get_duration(filename: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(filename),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(result.stdout.strip())


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    durations = {}

    for part in SCRIPT_PARTS:
        filename = OUTPUT_DIR / f"{part['id']}.mp3"
        gTTS(text=part["text"], lang="en", slow=False).save(str(filename))
        duration = get_duration(filename)
        durations[part["id"]] = duration
        print(f"Generated {filename.relative_to(PROJECT_ROOT)} (Duration: {duration:.2f}s)")

    metadata_path = OUTPUT_DIR / "audio_durations.json"
    metadata_path.write_text(json.dumps(durations, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
