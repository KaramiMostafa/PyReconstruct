"""Shared Qt runner for long plugin jobs and explicit GUI-thread writeback."""
from PySide6.QtCore import Qt, QThread, QTimer, Signal, Slot
from PySide6.QtWidgets import QDialog, QLabel, QProgressBar, QPushButton, QVBoxLayout


class _Worker(QThread):
    status = Signal(str)
    dispatch = Signal(object)

    def __init__(self, fn):
        super().__init__()
        self.fn, self.result, self.error = fn, None, None

    def run(self):
        try:
            self.result = self.fn(self)
        except Exception as e:
            self.error = e

    def on_ui(self, fn):
        # Synchronous handoff: at most one section's result is queued in memory.
        result = []
        def invoke():
            try:
                result.append((True, fn()))
            except Exception as e:
                result.append((False, e))
        self.dispatch.emit(invoke)
        ok, value = result[0]
        if not ok:
            raise value
        return value


class _Progress(QDialog):
    def __init__(self, parent, title, worker, cancellable=True):
        super().__init__(parent)
        self.worker = worker
        self.cancellable = cancellable
        self.setWindowTitle(title)
        layout = QVBoxLayout(self)
        self.label = QLabel(title)
        self.label.setWordWrap(True)
        layout.addWidget(self.label)
        bar = QProgressBar()
        bar.setRange(0, 0)
        layout.addWidget(bar)
        self.stop = QPushButton("Stop")
        self.stop.clicked.connect(self.reject)
        layout.addWidget(self.stop)
        self.stop.setVisible(cancellable)
        self.setMinimumWidth(370)
        worker.dispatch.connect(self.invoke, Qt.BlockingQueuedConnection)
        worker.status.connect(self.status)
        worker.finished.connect(self.accept)

    @Slot(object)
    def invoke(self, fn):
        fn()

    @Slot(str)
    def status(self, text):
        if self.stop.isEnabled():
            self.label.setText(text)

    def reject(self):
        if not self.cancellable:
            return
        self.worker.requestInterruption()
        self.stop.setEnabled(False)
        self.label.setText("Stopping safely. The active operation may need to finish.")

    def closeEvent(self, event):
        self.reject()
        event.ignore()


def run_task(parent, title, fn, *, cancellable=True):
    worker = _Worker(fn)
    dialog = _Progress(parent, title, worker, cancellable)
    QTimer.singleShot(0, worker.start)
    dialog.exec()
    worker.wait()
    # Parent-owned Qt dialogs otherwise retain each completed job, its closure and model.
    worker.fn = None
    dialog.setParent(None)
    if worker.error is not None:
        raise worker.error
    return worker.result


def compute_task(parent, title, fn):
    """Compute off-thread and discard a cancelled result before project mutation."""
    def work(worker):
        result = fn()
        if worker.isInterruptionRequested():
            raise InterruptedError("Stopped before applying changes.")
        return result
    return run_task(parent, title, work)


def report_task(parent, title, fn):
    """Keep Qt responsive while a non-interruptible report publishes its files."""
    return run_task(parent, title, lambda worker: fn(), cancellable=False)
