"""Build the final demo MP4 from the raw walkthrough and narration clips.

It places each narration clip at the exact moment its scene started in the
recording, trims the page load lead-in, and writes a web friendly MP4.

Run with any Python (it only calls ffmpeg and ffprobe):

    python demo/compose_demo.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RAW_AUDIO = REPO / "demo" / "raw" / "audio"
RAW_VIDEO = REPO / "demo" / "raw" / "video"
TARGET = REPO / "frontend" / "public" / "demo" / "protocolpilot-demo.mp4"


def run(command: list[str]) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-3000:])
        raise SystemExit(f"Command failed: {' '.join(command[:6])} ...")


def probe_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe") or "ffprobe"
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(result.stdout.strip())


def main() -> int:
    timeline = json.loads((RAW_VIDEO / "timeline.json").read_text(encoding="utf-8"))
    narration = json.loads((RAW_AUDIO / "durations.json").read_text(encoding="utf-8"))
    clips = {row["key"]: row for row in narration["segments"]}
    scenes = timeline["scenes"]
    total = float(timeline["total"])
    lead_in = float(timeline["lead_in"])

    walkthrough = RAW_VIDEO / "walkthrough.webm"
    if not walkthrough.exists():
        print("Missing demo/raw/video/walkthrough.webm. Run demo/record_demo.py first.")
        return 1

    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    narration_wav = RAW_VIDEO / "narration.wav"

    # Build a silence bed and delay every narration clip to its scene start.
    command = [ffmpeg, "-y", "-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=r=44100:cl=stereo"]
    filters = []
    labels = ["[0:a]"]
    for index, scene in enumerate(scenes, start=1):
        clip_path = Path(clips[scene["key"]]["file"])
        command += ["-i", str(clip_path)]
        delay_ms = max(0, int(round(float(scene["start"]) * 1000)))
        filters.append(f"[{index}:a]aresample=44100,adelay={delay_ms}|{delay_ms}[a{index}]")
        labels.append(f"[a{index}]")
    filter_complex = ";".join(filters) + ";" + "".join(labels) + f"amix=inputs={len(labels)}:duration=first:normalize=0[out]"
    command += ["-filter_complex", filter_complex, "-map", "[out]", "-t", f"{total:.3f}", "-c:a", "pcm_s16le", str(narration_wav)]
    run(command)

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    # Trim the page load lead-in so the video starts at the home page ready moment.
    mux = [
        ffmpeg, "-y",
        "-ss", f"{lead_in:.3f}", "-i", str(walkthrough),
        "-i", str(narration_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-pix_fmt", "yuv420p", "-r", "30",
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:a", "aac", "-b:a", "160k",
        "-t", f"{total:.3f}",
        "-movflags", "+faststart",
        str(TARGET),
    ]
    run(mux)
    seconds = probe_duration(TARGET)
    size_mb = TARGET.stat().st_size / (1024 * 1024)
    print(f"Wrote {TARGET} ({seconds:.1f}s, {size_mb:.2f} MB)")
    if seconds >= 120:
        print("Video is 2 minutes or longer. Shorten the narration or recording.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
