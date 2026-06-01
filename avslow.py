import argparse
from pathlib import Path

from ffmpeg_tools import run


def slow(video, output, ratio):
    if not (0.5 <= ratio <= 2.0):
        raise SystemExit(
            f"--ratio {ratio} outside ffmpeg atempo single-stage range [0.5, 2.0]"
        )
    run([
        "-i", str(video),
        "-filter:v", f"setpts=PTS/{ratio:.6f}",
        "-filter:a", f"atempo={ratio:.6f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k",
        str(output),
    ])
    print(f"done -> {output}  (played at {ratio*100:.1f}% speed)")


def main():
    ap = argparse.ArgumentParser(
        description="Slow (or speed up) a finished video together with its audio. "
                    "Typically run after avsync/avseq to make a slow-motion variant. "
                    "Input must already contain the audio you want stretched.",
    )
    ap.add_argument("video", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--ratio", type=float, required=True,
                    help="output playback speed (e.g. 0.85 = slowmo at 85%%; 1.2 = 120%%)")
    args = ap.parse_args()
    slow(args.video, args.output, args.ratio)


if __name__ == "__main__":
    main()
