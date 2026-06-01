import subprocess
import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


import os


def run(args):
    lvl = "info" if os.environ.get("AVSYNC_VERBOSE") else "error"
    subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", lvl, *args],
        check=True,
    )
