from ffmpeg_tools import run
from probe import get_resolution

EPS = 1e-3


def _resolve_overlaps(clips):
    """clips: list of dicts with master_start/master_end/in_start/in_end/freeze_after.
    Mutates: gap -> set previous.freeze_after; overlap -> trim previous's tail."""
    for i in range(1, len(clips)):
        prev = clips[i - 1]
        curr = clips[i]
        delta = curr['master_start'] - prev['master_end']
        if delta > EPS:
            prev['freeze_after'] = delta
        elif delta < -EPS:
            overlap = -delta
            seg_len = prev['in_end'] - prev['in_start']
            overlap = min(overlap, seg_len)
            prev['in_end'] -= overlap
            prev['master_end'] -= overlap


def build_sequence(clips_in, master_audio, out_path, fps=30):
    """clips_in: iterable of (path, master_start, master_end). Up to 4 entries."""
    clips_in = sorted(clips_in, key=lambda c: c[1])
    if not clips_in:
        raise ValueError("no clips")
    if len(clips_in) > 4:
        raise ValueError("max 4 clips")

    segs = [
        {'path': p, 'master_start': ms, 'master_end': me,
         'in_start': 0.0, 'in_end': me - ms, 'freeze_after': 0.0}
        for (p, ms, me) in clips_in
    ]
    _resolve_overlaps(segs)
    segs = [s for s in segs if s['in_end'] - s['in_start'] > EPS]
    if not segs:
        raise ValueError("all clips consumed by overlaps")

    W, H = get_resolution(segs[0]['path'])
    W -= W % 2
    H -= H % 2

    inputs = []
    filters = []
    for i, s in enumerate(segs):
        inputs += ['-i', str(s['path'])]
        chain = (
            f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=decrease,"
            f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1,"
            f"trim=start={s['in_start']:.3f}:end={s['in_end']:.3f},"
            f"setpts=PTS-STARTPTS,fps={fps}"
        )
        if s['freeze_after'] > EPS:
            chain += f",tpad=stop_mode=clone:stop_duration={s['freeze_after']:.3f}"
        chain += f"[v{i}]"
        filters.append(chain)

    concat_in = ''.join(f"[v{i}]" for i in range(len(segs)))
    filters.append(f"{concat_in}concat=n={len(segs)}:v=1:a=0[vout]")

    total_start = segs[0]['master_start']
    total_end = segs[-1]['master_end'] + segs[-1]['freeze_after']
    total_dur = total_end - total_start

    inputs += ['-ss', f"{total_start:.3f}", '-t', f"{total_dur:.3f}",
               '-i', str(master_audio)]
    audio_idx = len(segs)

    run(inputs + [
        '-filter_complex', ';'.join(filters),
        '-map', '[vout]', '-map', f'{audio_idx}:a:0',
        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
        '-c:a', 'aac', '-b:a', '192k',
        '-shortest',
        str(out_path),
    ])
    return segs, total_dur
