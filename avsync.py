import argparse
import sys
import tempfile
from pathlib import Path

from audio_load import load_mono
from matcher import find_offset
from muxer import cut_audio, mux, mux_side_by_side
from probe import get_resolution

MATCH_SR = 8000
LOW_SCORE = 0.3


def locate(video_path, master_audio):
    v = load_mono(video_path, MATCH_SR)
    if len(v) == 0:
        sys.exit(f"error: {video_path} has no audio track")
    dur = len(v) / MATCH_SR
    offset, score = find_offset(master_audio, v, MATCH_SR)
    return dur, offset, score


def main():
    ap = argparse.ArgumentParser(
        description="Replace a video's audio with the matching segment from a master audio file. "
                    "With --video2, produce a side-by-side merge of two simultaneously-shot videos.",
    )
    ap.add_argument("video", type=Path)
    ap.add_argument("master", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--video2", type=Path, default=None,
                    help="second simultaneous video; output will be hstacked")
    args = ap.parse_args()

    print("[1] decoding master audio", flush=True)
    m = load_mono(args.master, MATCH_SR)
    m_dur = len(m) / MATCH_SR
    print(f"    master: {m_dur:.2f}s")

    print("[2] locating video1 in master", flush=True)
    d1, o1, s1 = locate(args.video, m)
    print(f"    video1: dur={d1:.2f}s  offset={o1:.3f}s  score={s1:.3f}")
    if s1 < LOW_SCORE:
        print(f"warning: low match score for video1 ({s1:.3f})", file=sys.stderr)

    if args.video2 is None:
        if d1 > m_dur:
            sys.exit("error: video longer than master")
        print("[3] cutting & muxing", flush=True)
        with tempfile.TemporaryDirectory() as tmp:
            cut = Path(tmp) / "cut.wav"
            cut_audio(args.master, o1, d1, cut)
            mux(args.video, cut, args.output)
        print(f"done -> {args.output}")
        return

    print("[2b] locating video2 in master", flush=True)
    d2, o2, s2 = locate(args.video2, m)
    print(f"     video2: dur={d2:.2f}s  offset={o2:.3f}s  score={s2:.3f}")
    if s2 < LOW_SCORE:
        print(f"warning: low match score for video2 ({s2:.3f})", file=sys.stderr)

    common_start = max(o1, o2)
    common_end = min(o1 + d1, o2 + d2)
    common_dur = common_end - common_start
    if common_dur <= 0:
        sys.exit("error: videos do not overlap on master timeline")
    print(f"     common interval: [{common_start:.3f}, {common_end:.3f}]  ({common_dur:.3f}s)")

    s1_in_v1 = common_start - o1
    s2_in_v2 = common_start - o2

    print("[3] probing resolutions", flush=True)
    w1, h1 = get_resolution(args.video)
    w2, h2 = get_resolution(args.video2)
    target_h = min(h1, h2)
    if target_h % 2:
        target_h -= 1
    print(f"    video1 {w1}x{h1} | video2 {w2}x{h2} -> target height {target_h}")

    print("[4] cutting audio & muxing side-by-side", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        cut = Path(tmp) / "cut.wav"
        cut_audio(args.master, common_start, common_dur, cut)
        mux_side_by_side(
            args.video, s1_in_v1,
            args.video2, s2_in_v2,
            common_dur, cut, target_h, args.output,
        )
    print(f"done -> {args.output}")


if __name__ == "__main__":
    main()
