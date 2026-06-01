import argparse
import sys
import tempfile
from pathlib import Path

from audio_load import load_mono
from matcher import find_offset
from muxer import cut_audio, mux_side_by_side
from probe import get_resolution
from sequencer import build_sequence

MATCH_SR = 8000
LOW_SCORE = 0.3
MAX_CLIPS = 4


def locate(video, master_audio):
    v = load_mono(video, MATCH_SR)
    if len(v) == 0:
        sys.exit(f"error: {video} has no audio track")
    dur = len(v) / MATCH_SR
    off, score = find_offset(master_audio, v, MATCH_SR)
    return dur, off, score


def make_multiview(front, back, master_path, master_audio, tmp_dir, idx):
    d1, o1, s1 = locate(front, master_audio)
    d2, o2, s2 = locate(back, master_audio)
    print(f"  pair{idx}: front off={o1:.3f}s score={s1:.3f} | back off={o2:.3f}s score={s2:.3f}")
    if min(s1, s2) < LOW_SCORE:
        print(f"  warning: low score in pair{idx}", file=sys.stderr)
    cs, ce = max(o1, o2), min(o1 + d1, o2 + d2)
    if ce <= cs:
        sys.exit(f"error: pair{idx} videos do not overlap")
    w1, h1 = get_resolution(front)
    w2, h2 = get_resolution(back)
    th = min(h1, h2)
    th -= th % 2
    cut = tmp_dir / f"pair{idx}_a.wav"
    mv = tmp_dir / f"pair{idx}_mv.mp4"
    cut_audio(master_path, cs, ce - cs, cut)
    mux_side_by_side(front, cs - o1, back, cs - o2, ce - cs, cut, th, mv)
    print(f"  pair{idx}: multiview ready -> master [{cs:.3f}, {ce:.3f}]")
    return (mv, cs, ce)


def main():
    ap = argparse.ArgumentParser(
        description="Sequentially join up to 4 segments along the master timeline. "
                    "Use --pair for (front,back) multiview segments and/or --clip for pre-built ones. "
                    "Gaps freeze the previous frame; overlaps trim the previous clip's tail.")
    ap.add_argument("master", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--pair", nargs=2, action="append", default=[],
                    metavar=("FRONT", "BACK"),
                    help="multiview pair for one segment (repeatable)")
    ap.add_argument("--clip", action="append", default=[], type=Path,
                    help="pre-built clip for one segment (repeatable)")
    args = ap.parse_args()

    total = len(args.pair) + len(args.clip)
    if total == 0:
        sys.exit("error: at least one --pair or --clip is required")
    if total > MAX_CLIPS:
        sys.exit(f"error: max {MAX_CLIPS} segments (got {total})")

    print("[1] decoding master audio", flush=True)
    m_audio = load_mono(args.master, MATCH_SR)
    print(f"    master: {len(m_audio)/MATCH_SR:.2f}s")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        clips = []

        for i, (front, back) in enumerate(args.pair, 1):
            print(f"[2] building multiview pair {i}", flush=True)
            clips.append(make_multiview(Path(front), Path(back),
                                        args.master, m_audio, tmp, i))

        for i, p in enumerate(args.clip, 1):
            print(f"[2] locating clip {i}: {p}", flush=True)
            dur, off, score = locate(p, m_audio)
            print(f"    off={off:.3f}s  dur={dur:.2f}s  score={score:.3f}")
            if score < LOW_SCORE:
                print(f"  warning: low score for {p}", file=sys.stderr)
            clips.append((p, off, off + dur))

        clips.sort(key=lambda c: c[1])
        print("[3] schedule (sorted by master time):")
        for i, (p, s, e) in enumerate(clips, 1):
            print(f"    {i}. [{s:.3f}s, {e:.3f}s]  {p.name}")
        for i in range(1, len(clips)):
            d = clips[i][1] - clips[i - 1][2]
            if d > 0.01:
                print(f"    gap {d:.3f}s before #{i+1} -> freeze previous last frame")
            elif d < -0.01:
                print(f"    overlap {-d:.3f}s before #{i+1} -> trim previous tail")

        print("[4] rendering sequence", flush=True)
        segs, total_dur = build_sequence(clips, args.master, args.output)
        print(f"done -> {args.output}  ({total_dur:.2f}s)")


if __name__ == "__main__":
    main()
