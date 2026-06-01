"""GUI-callable pipeline functions. CLI scripts and this module both use the
same underlying modules; this module just removes argparse/sys.exit and exposes
the three workflows as plain functions that print progress to stdout."""

import tempfile
from pathlib import Path

from audio_load import load_mono
from matcher import find_offset
from muxer import cut_audio, mux, mux_side_by_side
from probe import get_resolution
from sequencer import build_sequence

MATCH_SR = 8000
LOW_SCORE = 0.3
MAX_CLIPS = 4


def _locate(video, master_audio):
    v = load_mono(video, MATCH_SR)
    if len(v) == 0:
        raise ValueError(f"{video} has no audio track")
    dur = len(v) / MATCH_SR
    off, score = find_offset(master_audio, v, MATCH_SR)
    return dur, off, score


def run_single(video: Path, master: Path, output: Path):
    print("[1/4] decoding video audio")
    v = load_mono(video, MATCH_SR)
    if len(v) == 0:
        raise ValueError("video has no audio track")
    vd = len(v) / MATCH_SR
    print(f"      video audio: {vd:.2f}s")

    print("[2/4] decoding master audio")
    m = load_mono(master, MATCH_SR)
    md = len(m) / MATCH_SR
    print(f"      master audio: {md:.2f}s")
    if vd > md:
        raise ValueError("video longer than master")

    print("[3/4] matching")
    off, score = find_offset(m, v, MATCH_SR)
    print(f"      offset: {off:.3f}s   score: {score:.3f}")
    if score < LOW_SCORE:
        print(f"warning: low match score ({score:.3f})")

    print("[4/4] cutting & muxing")
    with tempfile.TemporaryDirectory() as tmp:
        cut = Path(tmp) / "cut.wav"
        cut_audio(master, off, vd, cut)
        mux(video, cut, output)
    print(f"done -> {output}")


def run_multiview(video1: Path, video2: Path, master: Path, output: Path):
    print("[1] decoding master audio")
    m = load_mono(master, MATCH_SR)
    print(f"    master: {len(m)/MATCH_SR:.2f}s")

    print("[2] locating video1")
    d1, o1, s1 = _locate(video1, m)
    print(f"    video1: dur={d1:.2f}s  offset={o1:.3f}s  score={s1:.3f}")
    if s1 < LOW_SCORE:
        print(f"warning: low score for video1 ({s1:.3f})")

    print("[2b] locating video2")
    d2, o2, s2 = _locate(video2, m)
    print(f"     video2: dur={d2:.2f}s  offset={o2:.3f}s  score={s2:.3f}")
    if s2 < LOW_SCORE:
        print(f"warning: low score for video2 ({s2:.3f})")

    cs = max(o1, o2)
    ce = min(o1 + d1, o2 + d2)
    if ce <= cs:
        raise ValueError("videos do not overlap on master timeline")
    print(f"     common: [{cs:.3f}, {ce:.3f}]  ({ce-cs:.3f}s)")

    print("[3] probing resolutions")
    w1, h1 = get_resolution(video1)
    w2, h2 = get_resolution(video2)
    th = min(h1, h2); th -= th % 2
    print(f"    {w1}x{h1} | {w2}x{h2} -> target height {th}")

    print("[4] cutting audio & muxing side-by-side")
    with tempfile.TemporaryDirectory() as tmp:
        cut = Path(tmp) / "cut.wav"
        cut_audio(master, cs, ce - cs, cut)
        mux_side_by_side(video1, cs - o1, video2, cs - o2, ce - cs, cut, th, output)
    print(f"done -> {output}")


def run_sequence(master: Path, output: Path, pairs, clips):
    total = len(pairs) + len(clips)
    if total == 0:
        raise ValueError("at least one pair or clip required")
    if total > MAX_CLIPS:
        raise ValueError(f"max {MAX_CLIPS} segments (got {total})")

    print("[1] decoding master audio")
    m_audio = load_mono(master, MATCH_SR)
    print(f"    master: {len(m_audio)/MATCH_SR:.2f}s")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        items = []
        for i, (front, back) in enumerate(pairs, 1):
            print(f"[2] building multiview pair {i}")
            d1, o1, s1 = _locate(front, m_audio)
            d2, o2, s2 = _locate(back, m_audio)
            print(f"  pair{i}: front off={o1:.3f}s score={s1:.3f} | "
                  f"back off={o2:.3f}s score={s2:.3f}")
            if min(s1, s2) < LOW_SCORE:
                print(f"warning: low score in pair {i}")
            cs = max(o1, o2); ce = min(o1 + d1, o2 + d2)
            if ce <= cs:
                raise ValueError(f"pair {i} videos do not overlap")
            w1, h1 = get_resolution(front)
            w2, h2 = get_resolution(back)
            th = min(h1, h2); th -= th % 2
            cut = tmp / f"pair{i}_a.wav"
            mv = tmp / f"pair{i}_mv.mp4"
            cut_audio(master, cs, ce - cs, cut)
            mux_side_by_side(front, cs - o1, back, cs - o2, ce - cs, cut, th, mv)
            items.append((mv, cs, ce))

        for i, p in enumerate(clips, 1):
            print(f"[2] locating clip {i}: {p}")
            dur, off, score = _locate(p, m_audio)
            print(f"    off={off:.3f}s  dur={dur:.2f}s  score={score:.3f}")
            if score < LOW_SCORE:
                print(f"warning: low score for {p}")
            items.append((p, off, off + dur))

        items.sort(key=lambda c: c[1])
        print("[3] schedule:")
        for i, (p, s, e) in enumerate(items, 1):
            print(f"    {i}. [{s:.3f}s, {e:.3f}s]  {Path(p).name}")
        for i in range(1, len(items)):
            d = items[i][1] - items[i-1][2]
            if d > 0.01:
                print(f"    gap {d:.3f}s before #{i+1} -> freeze")
            elif d < -0.01:
                print(f"    overlap {-d:.3f}s before #{i+1} -> trim")

        print("[4] rendering sequence")
        _, total_dur = build_sequence(items, master, output)
        print(f"done -> {output} ({total_dur:.2f}s)")
