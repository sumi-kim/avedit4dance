import re
import subprocess
from ffmpeg_tools import FFMPEG

_RES = re.compile(r"\b(\d{2,5})x(\d{2,5})\b")


def get_resolution(path):
    r = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True)
    for line in r.stderr.splitlines():
        if "Video:" in line:
            m = _RES.search(line)
            if m:
                return int(m.group(1)), int(m.group(2))
    raise RuntimeError(f"could not parse resolution from ffmpeg output: {path}")
