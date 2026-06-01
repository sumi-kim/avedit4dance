from ffmpeg_tools import run


def cut_audio(src, start_sec, duration_sec, out_path):
    run([
        "-ss", f"{start_sec:.3f}", "-i", str(src),
        "-t", f"{duration_sec:.3f}",
        "-vn", "-ac", "2", "-c:a", "pcm_s16le",
        str(out_path),
    ])


def mux(video_path, audio_path, out_path):
    run([
        "-i", str(video_path), "-i", str(audio_path),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(out_path),
    ])


def mux_side_by_side(v1, s1, v2, s2, duration, audio_path, height, out_path):
    fc = (
        f"[0:v]scale=-2:{height},setsar=1[a];"
        f"[1:v]scale=-2:{height},setsar=1[b];"
        f"[a][b]hstack=inputs=2[v]"
    )
    run([
        "-ss", f"{s1:.3f}", "-t", f"{duration:.3f}", "-i", str(v1),
        "-ss", f"{s2:.3f}", "-t", f"{duration:.3f}", "-i", str(v2),
        "-i", str(audio_path),
        "-filter_complex", fc,
        "-map", "[v]", "-map", "2:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(out_path),
    ])
