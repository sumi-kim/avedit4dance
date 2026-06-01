package com.avsync.app

import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts.CreateDocument
import androidx.activity.result.contract.ActivityResultContracts.OpenDocument
import androidx.activity.viewModels
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.collectAsState
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

class MainActivity : ComponentActivity() {
    private val vm: ProcessVm by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { MaterialTheme { AppScreen(vm) } }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun AppScreen(vm: ProcessVm) {
    val s by vm.state.collectAsState()

    val pickVideo = rememberLauncherForActivityResult(OpenDocument()) { u: Uri? ->
        u?.let { vm.setVideo(it) }
    }
    val pickMaster = rememberLauncherForActivityResult(OpenDocument()) { u: Uri? ->
        u?.let { vm.setMaster(it) }
    }
    val pickOutput = rememberLauncherForActivityResult(CreateDocument("video/mp4")) { u: Uri? ->
        u?.let { vm.setOutput(it) }
    }

    Scaffold(topBar = { TopAppBar(title = { Text("avsync") }) }) { pad ->
        Column(
            Modifier.padding(pad).padding(16.dp).fillMaxSize(),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            FileRow("Video", s.video, enabled = !s.running) {
                pickVideo.launch(arrayOf("video/*"))
            }
            FileRow("Master audio", s.master, enabled = !s.running) {
                pickMaster.launch(arrayOf("audio/*", "video/*"))
            }
            FileRow("Output", s.output, enabled = !s.running) {
                pickOutput.launch("output.mp4")
            }

            Button(
                onClick = { vm.start() },
                enabled = !s.running && s.video != null && s.master != null && s.output != null,
                modifier = Modifier.fillMaxWidth(),
            ) { Text(if (s.running) "Working..." else "Start") }

            if (s.running) LinearProgressIndicator(Modifier.fillMaxWidth())

            Text(
                s.log,
                modifier = Modifier
                    .weight(1f).fillMaxWidth()
                    .verticalScroll(rememberScrollState()),
                style = MaterialTheme.typography.bodySmall,
            )
        }
    }
}

@Composable
private fun FileRow(label: String, uri: Uri?, enabled: Boolean, onPick: () -> Unit) {
    Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
        Button(onClick = onPick, enabled = enabled) { Text(label) }
        Spacer(Modifier.width(8.dp))
        Text(uri?.lastPathSegment ?: "(not selected)",
             style = MaterialTheme.typography.bodySmall)
    }
}
