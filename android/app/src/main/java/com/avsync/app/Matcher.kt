package com.avsync.app

import org.jtransforms.fft.DoubleFFT_1D
import kotlin.math.max
import kotlin.math.sqrt

object Matcher {
    private const val EPS = 1e-12

    fun rmsEnvelope(signal: FloatArray, sampleRate: Int, hopMs: Int = 10): Pair<FloatArray, Int> {
        val hop = max(1, sampleRate * hopMs / 1000)
        val frames = signal.size / hop
        val env = FloatArray(frames)
        for (i in 0 until frames) {
            var sum = 0.0
            val base = i * hop
            for (j in 0 until hop) {
                val x = signal[base + j].toDouble()
                sum += x * x
            }
            env[i] = sqrt(sum / hop).toFloat()
        }
        return env to hop
    }

    /** Returns (offsetSec, nccScore) of best alignment of `query` inside `master`. */
    fun findOffset(master: FloatArray, query: FloatArray, sampleRate: Int, hopMs: Int = 10): Pair<Double, Float> {
        val (mEnv, hop) = rmsEnvelope(master, sampleRate, hopMs)
        val (qEnv, _) = rmsEnvelope(query, sampleRate, hopMs)
        require(qEnv.size <= mEnv.size) { "query envelope longer than master envelope" }

        val M = mEnv.size
        val Q = qEnv.size
        val outLen = M - Q + 1

        val mD = DoubleArray(M) { mEnv[it].toDouble() }
        val qMean = qEnv.average()
        val qD = DoubleArray(Q) { qEnv[it].toDouble() - qMean }

        val num = fftCorrelate(mD, qD, outLen)

        val cum = DoubleArray(M + 1)
        val cumSq = DoubleArray(M + 1)
        for (i in 0 until M) {
            cum[i + 1] = cum[i] + mD[i]
            cumSq[i + 1] = cumSq[i] + mD[i] * mD[i]
        }
        val qNorm = sqrt(qD.sumOf { it * it })

        var bestK = 0
        var bestScore = Float.NEGATIVE_INFINITY
        for (k in 0 until outLen) {
            val wSum = cum[k + Q] - cum[k]
            val wSumSq = cumSq[k + Q] - cumSq[k]
            val wVar = max(0.0, wSumSq - wSum * wSum / Q)
            val denom = sqrt(wVar) * qNorm + EPS
            val ncc = (num[k] / denom).toFloat()
            if (ncc > bestScore) { bestScore = ncc; bestK = k }
        }
        return (bestK.toDouble() * hop / sampleRate) to bestScore
    }

    /** Cross-correlation via FFT: returns numerator length outLen (= M - Q + 1). */
    private fun fftCorrelate(m: DoubleArray, q: DoubleArray, outLen: Int): DoubleArray {
        val n = nextPow2(m.size + q.size)
        val mC = DoubleArray(2 * n)
        val qC = DoubleArray(2 * n)
        for (i in m.indices) mC[2 * i] = m[i]
        for (i in q.indices) qC[2 * i] = q[i]

        val fft = DoubleFFT_1D(n.toLong())
        fft.complexForward(mC)
        fft.complexForward(qC)

        val prod = DoubleArray(2 * n)
        for (i in 0 until n) {
            val mr = mC[2 * i]; val mi = mC[2 * i + 1]
            val qr = qC[2 * i]; val qi = -qC[2 * i + 1] // conj
            prod[2 * i] = mr * qr - mi * qi
            prod[2 * i + 1] = mr * qi + mi * qr
        }
        fft.complexInverse(prod, true)
        return DoubleArray(outLen) { prod[2 * it] }
    }

    private fun nextPow2(x: Int): Int {
        var n = 1
        while (n < x) n = n shl 1
        return n
    }
}
