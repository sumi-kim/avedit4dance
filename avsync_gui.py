import sys
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLineEdit, QTextEdit, QTabWidget,
    QFileDialog, QGroupBox, QFormLayout, QMessageBox,
)

import pipeline


class StreamWriter(QObject):
    line = Signal(str)

    def write(self, text):
        for ln in text.splitlines():
            if ln.strip():
                self.line.emit(ln)

    def flush(self): pass
    def isatty(self): return False


class Worker(QObject):
    finished = Signal()
    failed = Signal(str)

    def __init__(self, fn, args):
        super().__init__()
        self.fn = fn
        self.args = args

    def run(self):
        try:
            self.fn(*self.args)
            self.finished.emit()
        except Exception as e:
            self.failed.emit(str(e))


def _open_video(parent):
    p, _ = QFileDialog.getOpenFileName(
        parent, "Select video", "",
        "Video (*.mp4 *.mov *.mkv *.avi *.webm);;All (*)")
    return p


def _open_audio(parent):
    p, _ = QFileDialog.getOpenFileName(
        parent, "Select audio/master", "",
        "Audio/Video (*.wav *.mp3 *.m4a *.aac *.flac *.mp4 *.mov *.mkv);;All (*)")
    return p


def _save_video(parent):
    p, _ = QFileDialog.getSaveFileName(
        parent, "Save output", "output.mp4", "MP4 (*.mp4);;All (*)")
    return p


class PathPicker(QWidget):
    def __init__(self, dialog_fn):
        super().__init__()
        self.dialog_fn = dialog_fn
        lay = QHBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0)
        self.edit = QLineEdit()
        btn = QPushButton("..."); btn.setFixedWidth(36)
        btn.clicked.connect(self._browse)
        lay.addWidget(self.edit); lay.addWidget(btn)

    def _browse(self):
        p = self.dialog_fn(self)
        if p:
            self.edit.setText(p)

    def path(self):
        t = self.edit.text().strip()
        return Path(t) if t else None


class SingleTab(QWidget):
    def __init__(self):
        super().__init__()
        form = QFormLayout(self)
        self.video = PathPicker(_open_video)
        self.master = PathPicker(_open_audio)
        self.output = PathPicker(_save_video)
        form.addRow("Video:", self.video)
        form.addRow("Master audio:", self.master)
        form.addRow("Output:", self.output)

    def args(self):
        v, m, o = self.video.path(), self.master.path(), self.output.path()
        if not (v and m and o):
            raise ValueError("Video, master, and output paths are all required.")
        return (v, m, o)


class MultiviewTab(QWidget):
    def __init__(self):
        super().__init__()
        form = QFormLayout(self)
        self.v1 = PathPicker(_open_video)
        self.v2 = PathPicker(_open_video)
        self.master = PathPicker(_open_audio)
        self.output = PathPicker(_save_video)
        form.addRow("Video 1 (left):", self.v1)
        form.addRow("Video 2 (right):", self.v2)
        form.addRow("Master audio:", self.master)
        form.addRow("Output:", self.output)

    def args(self):
        v1, v2, m, o = (self.v1.path(), self.v2.path(),
                        self.master.path(), self.output.path())
        if not all([v1, v2, m, o]):
            raise ValueError("All four paths required.")
        return (v1, v2, m, o)


class SequenceTab(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.master = PathPicker(_open_audio)
        self.output = PathPicker(_save_video)
        form.addRow("Master audio:", self.master)
        form.addRow("Output:", self.output)
        lay.addLayout(form)

        self.rows = []
        for i in range(4):
            box = QGroupBox(f"Segment {i + 1}")
            box.setCheckable(True)
            box.setChecked(i < 2)
            inner = QFormLayout(box)
            front = PathPicker(_open_video)
            back = PathPicker(_open_video)
            inner.addRow("Front (or clip):", front)
            inner.addRow("Back (optional, for pair):", back)
            lay.addWidget(box)
            self.rows.append((box, front, back))

    def args(self):
        m, o = self.master.path(), self.output.path()
        if not (m and o):
            raise ValueError("Master and output required.")
        pairs, clips = [], []
        for box, front, back in self.rows:
            if not box.isChecked():
                continue
            f, b = front.path(), back.path()
            if not f:
                continue
            if b:
                pairs.append((f, b))
            else:
                clips.append(f)
        if not (pairs or clips):
            raise ValueError("At least one segment must have a Front file.")
        return (m, o, pairs, clips)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("avsync GUI")
        self.resize(840, 680)
        cw = QWidget(); self.setCentralWidget(cw)
        lay = QVBoxLayout(cw)

        self.tabs = QTabWidget()
        self.single = SingleTab()
        self.multiview = MultiviewTab()
        self.sequence = SequenceTab()
        self.tabs.addTab(self.single, "Single")
        self.tabs.addTab(self.multiview, "Multiview")
        self.tabs.addTab(self.sequence, "Sequence")
        lay.addWidget(self.tabs)

        row = QHBoxLayout()
        self.start_btn = QPushButton("Start")
        self.start_btn.clicked.connect(self._on_start)
        self.clear_btn = QPushButton("Clear log")
        self.clear_btn.clicked.connect(lambda: self.log.clear())
        row.addWidget(self.start_btn)
        row.addWidget(self.clear_btn)
        row.addStretch()
        lay.addLayout(row)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setStyleSheet("font-family: Consolas, monospace; font-size: 12px;")
        lay.addWidget(self.log, 1)

        self._old_out = None
        self._old_err = None
        self.thread = None
        self.worker = None
        self.stream = None

    def _append(self, text):
        self.log.append(text)
        self.log.moveCursor(QTextCursor.End)

    def _on_start(self):
        idx = self.tabs.currentIndex()
        try:
            if idx == 0:
                args = self.single.args()
                fn = pipeline.run_single
            elif idx == 1:
                args = self.multiview.args()
                fn = pipeline.run_multiview
            else:
                args = self.sequence.args()
                fn = pipeline.run_sequence
        except Exception as e:
            QMessageBox.warning(self, "Input error", str(e))
            return

        self.start_btn.setEnabled(False)
        self._append("--- start ---")

        self.stream = StreamWriter()
        self.stream.line.connect(self._append, Qt.QueuedConnection)
        self._old_out, self._old_err = sys.stdout, sys.stderr
        sys.stdout = self.stream
        sys.stderr = self.stream

        self.thread = QThread()
        self.worker = Worker(fn, args)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self._on_done)
        self.worker.failed.connect(self._on_failed)
        self.worker.finished.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.thread.start()

    def _restore_streams(self):
        if self._old_out is not None:
            sys.stdout = self._old_out
            sys.stderr = self._old_err
            self._old_out = self._old_err = None

    def _on_done(self):
        self._restore_streams()
        self.start_btn.setEnabled(True)
        self._append("[OK]")

    def _on_failed(self, msg):
        self._restore_streams()
        self.start_btn.setEnabled(True)
        self._append(f"[FAILED] {msg}")
        QMessageBox.critical(self, "Failed", msg)


def main():
    app = QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
