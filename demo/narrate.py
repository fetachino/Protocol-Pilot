"""Create the narration audio clips for the ProtocolPilot demo video.

Run with any Python that has edge-tts installed:

    python demo/narrate.py

It reads demo/narration.json, writes one MP3 per scene under
demo/raw/audio, and saves the duration of each clip to durations.json.
"""

from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
import sys
from pathlib import Path

import edge_tts

REPO = Path(__file__).resolve().parent.parent
PLAN = REPO / "demo" / "narration.json"
OUT_DIR = REPO / "demo" / "raw" / "audio"


def duration_seconds(path: Path) -> float:
    """Ask ffprobe how long an audio file is."""
    ffprobe = shutil.which("ffprobe") or "ffprobe"
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return round(float(result.stdout.strip()), 3)


async def main() -> int:
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    voice = plan["voice"]
    rate = plan.get("rate", "+0%")
    pitch = plan.get("pitch", "+0Hz")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    rows = []
    for index, segment in enumerate(plan["segments"]):
        target = OUT_DIR / f"{index:02d}-{segment['key']}.mp3"
        if not target.exists() or target.stat().st_size < 1000:
            communicate = edge_tts.Communicate(segment["text"], voice, rate=rate, pitch=pitch)
            await communicate.save(str(target))
        seconds = duration_seconds(target)
        rows.append({"index": index, "key": segment["key"], "file": str(target), "duration": seconds, "text": segment["text"]})
        print(f"{index}. {segment['key']:<10} {seconds:6.2f}s  {target.name}")

    total = round(sum(row["duration"] for row in rows), 3)
    payload = {"voice": voice, "rate": rate, "pitch": pitch, "total": total, "segments": rows}
    (OUT_DIR / "durations.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Total narration: {total:.2f}s")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
