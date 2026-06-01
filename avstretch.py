import argparse
import sys
from pathlib import Path

from ffmpeg_tools import run


def stretch(input_path, output_path, ratio):
    """Time-stretch a video so it plays back at the master's speed.
    ratio: input speed relative to master (0.85 = input was at 85% speed)."""
    if ratio <= 0:
        raise ValueError("ratio must be > 0")
    speed = 1.0 / ratio
    if not (0.5 <= speed <= 2.0):
        raise ValueError(
            f"speed {speed:.3f} (=1/{ratio}) outside ffmpeg atempo's single-stage "
            "range [0.5, 2.0]; atempo chaining is not supported here."
        )
    run([
        "-i", str(input_path),
        "-filter:v", f"setpts=PTS*{ratio:.6f}",
        "-filter:a", f"atempo={speed:.6f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k",
        str(output_path),
    ])


def main():
    ap = argparse.ArgumentParser(
        description="Time-stretch a video to compensate for off-speed playback against a master. "
                    "--ratio < 1.0 means the input was recorded slower than master (will be sped up).",
    )
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--ratio", type=float, required=True,
                    help="input speed relative to master (e.g. 0.85 = input is 85%% of master)")
    args = ap.parse_args()

    speed = 1.0 / args.ratio
    print(f"input was at {args.ratio*100:.2f}% of master speed")
    print(f"applying speed factor {speed:.4f} (video PTS * {args.ratio:.4f}, atempo={speed:.4f})")
    stretch(args.input, args.output, args.ratio)
    print(f"done -> {args.output}")


if __name__ == "__main__":
    main()
