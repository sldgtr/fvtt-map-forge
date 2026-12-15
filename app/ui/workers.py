"""Workers return plain data; GUI objects are only touched by main-thread slots."""
import logging
from collections.abc import Callable
from threading import Event

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

from app.analysis.models import Cancelled


class WorkerSignals(QObject):
    progress = Signal(str, int)
    success = Signal(object)
    failure = Signal(str)
    finished = Signal()


class Worker(QRunnable):
    def __init__(self, function: Callable) -> None:
        super().__init__()
        self.function = function
        self.signals = WorkerSignals()
        self.cancel = Event()

    @Slot()
    def run(self) -> None:
        try:
            self.signals.success.emit(self.function())
        except Cancelled:
            pass
        except Exception as error:
            logging.getLogger(__name__).exception("Background operation failed")
            self.signals.failure.emit(str(error))
        finally:
            self.signals.finished.emit()


class Jobs(QObject):
    busy_changed = Signal(bool)
    failed = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(2)
        self.pending: set[Worker] = set()

    def start(self, function: Callable, success: Callable) -> None:
        worker = Worker(function)
        self._start(worker, success)

    def start_analysis(self, function, success, progress):
        worker = Worker(lambda: function(worker.cancel, worker.signals.progress.emit))
        worker.signals.progress.connect(progress)
        self._start(worker, success)
        return worker

    def _start(self, worker, success):
        self.pending.add(worker)
        worker.signals.success.connect(success)
        worker.signals.failure.connect(self.failed)
        worker.signals.finished.connect(lambda: self._finished(worker))
        self.busy_changed.emit(True)
        self.pool.start(worker)

    def _finished(self, worker: Worker) -> None:
        self.pending.discard(worker)
        self.busy_changed.emit(bool(self.pending))
