package com.avsync.app

import android.content.Context
import android.net.Uri
import com.arthenica.ffmpegkit.FFmpegKit
import com.arthenica.ffmpegkit.FFmpegKitConfig
import com.arthenica.ffmpegkit.ReturnCode
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.UUID

class FfmpegError(msg: String) : RuntimeException(msg)

object AudioOps {

    /** Decode any media URI to mono float32 PCM at the given sample rate. */
    fun loadMono(context: Context, input: Uri, sampleRate: Int): FloatArray {
        val safIn = FFmpegKitConfig.getSafParameterForRead(context, input)
        val tmp = File(context.cacheDir, "load_${UUID.randomUUID()}.f32")
        try {
            val cmd = arrayOf("-y", "-i", safIn,
                "-f", "f32le", "-ac", "1", "-ar", sampleRate.toString(),
                tmp.absolutePath)
            val session = FFmpegKit.executeWithArguments(cmd)
            if (!ReturnCode.isSuccess(session.returnCode)) {
                throw FfmpegError("decode failed: ${session.failStackTrace}")
            }
            val bytes = tmp.readBytes()
            val floats = FloatArray(bytes.size / 4)
            ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer().get(floats)
            return floats
        } finally {
            tmp.delete()
        }
    }

    /** Cut a segment from `master` (URI) into a temporary WAV file; return that file. */
    fun cutAudio(context: Context, master: Uri, startSec: Double, durationSec: Double): File {
        val safIn = FFmpegKitConfig.getSafParameterForRead(context, master)
        val out = File(context.cacheDir, "cut_${UUID.randomUUID()}.wav")
        val cmd = arrayOf("-y",
            "-ss", "%.3f".format(startSec),
            "-i", safIn,
            "-t", "%.3f".format(durationSec),
            "-vn", "-ac", "2", "-c:a", "pcm_s16le",
            out.absolutePath)
        val session = FFmpegKit.executeWithArguments(cmd)
        if (!ReturnCode.isSuccess(session.returnCode)) {
            out.delete()
            throw FfmpegError("cut failed: ${session.failStackTrace}")
        }
        return out
    }

    /** Mux: video stream from `video` URI + audio from local cut file -> output URI. */
    fun mux(context: Context, video: Uri, audioFile: File, output: Uri) {
        val safVid = FFmpegKitConfig.getSafParameterForRead(context, video)
        val safOut = FFmpegKitConfig.getSafParameterForWrite(context, output)
        val cmd = arrayOf("-y",
            "-i", safVid,
            "-i", audioFile.absolutePath,
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            safOut)
        val session = FFmpegKit.executeWithArguments(cmd)
        if (!ReturnCode.isSuccess(session.returnCode)) {
            throw FfmpegError("mux failed: ${session.failStackTrace}")
        }
    }
}
