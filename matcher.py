import numpy as np
from scipy.signal import correlate


def rms_envelope(signal, sample_rate, hop_ms=10):
    hop = max(1, int(sample_rate * hop_ms / 1000))
    n = (len(signal) // hop) * hop
    frames = signal[:n].astype(np.float32).reshape(-1, hop)
    env = np.sqrt(np.mean(frames * frames, axis=1))
    return env, hop


def find_offset(master, query, sample_rate, hop_ms=10):
    m, hop = rms_envelope(master, sample_rate, hop_ms)
    q, _ = rms_envelope(query, sample_rate, hop_ms)
    if len(q) > len(m):
        raise ValueError("query envelope longer than master envelope")

    q = q - q.mean()
    M, Q = len(m), len(q)

    num = correlate(m, q, mode="valid", method="fft")

    # Windowed NCC denominator via cumulative sums on m.
    m64 = m.astype(np.float64)
    cum = np.concatenate([[0.0], np.cumsum(m64)])
    cum_sq = np.concatenate([[0.0], np.cumsum(m64 * m64)])
    w_sum = cum[Q:] - cum[:M - Q + 1]
    w_sumsq = cum_sq[Q:] - cum_sq[:M - Q + 1]
    w_var = np.maximum(w_sumsq - w_sum * w_sum / Q, 0.0)
    denom = np.sqrt(w_var) * (np.linalg.norm(q) + 1e-12) + 1e-12

    ncc = num / denom
    best = int(np.argmax(ncc))
    return best * hop / sample_rate, float(ncc[best])
