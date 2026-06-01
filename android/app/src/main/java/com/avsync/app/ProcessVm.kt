package com.avsync.app

import android.app.Application
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private const val MATCH_SR = 8000
private const val LOW_SCORE = 0.3f

data class UiState(
    val video: Uri? = null,
    val master: Uri? = null,
    val output: Uri? = null,
    val running: Boolean = false,
    val log: String = "",
    val done: Boolean = false,
)

class ProcessVm(app: Application) : AndroidViewModel(app) {
    private val _state = MutableStateFlow(UiState())
    val state = _state.asStateFlow()

    fun setVideo(u: Uri?)  { _state.value = _state.value.copy(video = u, done = false) }
    fun setMaster(u: Uri?) { _state.value = _state.value.copy(master = u, done = false) }
    fun setOutput(u: Uri?) { _state.value = _state.value.copy(output = u, done = false) }

    fun start() {
        val s = _state.value
        val v = s.video ?: return
        val m = s.master ?: return
        val o = s.output ?: return
        _state.value = s.copy(running = true, log = "", done = false)

        viewModelScope.launch {
            withContext(Dispatchers.Default) {
                runCatching { process(v, m, o) }
                    .onFailure { append("error: ${it.message}") }
            }
            _state.value = _state.value.copy(running = false, done = true)
        }
    }

    private suspend fun process(video: Uri, master: Uri, output: Uri) {
        val ctx = getApplication<Application>()
        append("[1/4] decoding video audio")
        val vAudio = AudioOps.loadMono(ctx, video, MATCH_SR)
        val vDur = vAudio.size.toDouble() / MATCH_SR
        append("      video audio: %.2fs".format(vDur))

        append("[2/4] decoding master audio")
        val mAudio = AudioOps.loadMono(ctx, master, MATCH_SR)
        val mDur = mAudio.size.toDouble() / MATCH_SR
        append("      master audio: %.2fs".format(mDur))
        require(vDur <= mDur) { "video longer than master" }

        append("[3/4] matching")
        val (offset, score) = Matcher.findOffset(mAudio, vAudio, MATCH_SR)
        append("      offset=%.3fs  score=%.3f".format(offset, score))
        if (score < LOW_SCORE) append("warning: low match score (%.3f)".format(score))

        append("[4/4] cutting & muxing")
        val cut = AudioOps.cutAudio(ctx, master, offset, vDur)
        try {
            AudioOps.mux(ctx, video, cut, output)
        } finally {
            cut.delete()
        }
        append("done")
    }

    private fun append(line: String) {
        _state.value = _state.value.copy(log = _state.value.log + line + "\n")
    }
}
