import subprocess
import numpy as np
from ffmpeg_tools import FFMPEG


def load_mono(path, sample_rate):
    cmd = [
        FFMPEG, "-v", "error", "-i", str(path),
        "-f", "f32le", "-ac", "1", "-ar", str(sample_rate),
        "-",
    ]
    raw = subprocess.run(cmd, check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, dtype=np.float32)
