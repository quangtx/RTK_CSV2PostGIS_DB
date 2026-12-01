# -*- coding: utf-8 -*-
"""Chay thuat toan Processing tu bang dieu khien, theo dung cach QGIS lam.

  * QgsProcessingAlgRunnerTask: chay nen trong Task Manager cua QGIS (thanh tien
    trinh o goc duoi, huy duoc), giao dien khong dong bang.
  * Nap lop ket qua bang processing.gui.Postprocessing - cung ham hop thoai
    Processing dung: ten lop, kieu hien thi, nhom ket qua theo thiet lap QGIS.
  * Ghi vao Processing > History, nen chay lai / sao chep lenh tu do duoc.
"""
from __future__ import annotations
import time

from qgis.core import (QgsApplication, QgsProcessingAlgRunnerTask,
                       QgsProcessingContext, QgsProcessingFeedback, QgsProject)
from qgis.PyQt.QtCore import QObject, pyqtSignal


class DockFeedback(QgsProcessingFeedback):
    """Feedback an toan luong: moi thong diep di qua tin hieu Qt."""

    def __init__(self, bridge):
        super().__init__()
        self.bridge = bridge

    def setProgressText(self, text):
        super().setProgressText(text)
        self.bridge.message.emit("info", text)

    def pushInfo(self, text):
        super().pushInfo(text)
        self.bridge.message.emit("info", text)

    def pushWarning(self, text):
        super().pushWarning(text)
        self.bridge.message.emit("warn", text)

    def reportError(self, text, fatalError=False):
        super().reportError(text, fatalError)
        self.bridge.message.emit("bad", text)

    def pushCommandInfo(self, text):
        super().pushCommandInfo(text)
        self.bridge.message.emit("cmd", text)

    def pushDebugInfo(self, text):
        super().pushDebugInfo(text)

    def pushConsoleInfo(self, text):
        super().pushConsoleInfo(text)


class Run(QObject):
    """Mot lan chay. Giu song thuat toan/context/feedback den khi xong."""

    message = pyqtSignal(str, str)          # muc do, van ban
    progress = pyqtSignal(float)
    finished = pyqtSignal(bool, dict)       # thanh cong?, ket qua

    def __init__(self, alg_id, params, parent=None):
        super().__init__(parent)
        self.alg_id = alg_id
        self.params = dict(params)
        self.alg = QgsApplication.processingRegistry().createAlgorithmById(alg_id)
        self.context = QgsProcessingContext()
        project = QgsProject.instance()
        self.context.setProject(project)
        self.context.setTransformContext(project.transformContext())
        self.feedback = DockFeedback(self)
        self.context.setFeedback(self.feedback)
        self.feedback.progressChanged.connect(self.progress.emit)
        self.task = None
        self.started = None

    def python_command(self):
        try:
            return self.alg.asPythonCommand(self.params, self.context)
        except Exception:
            return u""

    def qgis_process_command(self):
        try:
            cmd, ok = self.alg.asQgisProcessCommand(self.params, self.context)
            return cmd if ok else u""
        except Exception:
            return u""

    def start(self):
        if self.alg is None:
            self.message.emit("bad", u"Không tìm thấy thuật toán %s." % self.alg_id)
            return False
        ok, msg = self.alg.checkParameterValues(self.params, self.context)
        if not ok:
            self.message.emit("bad", msg)
            return False
        cmd = self.python_command()
        if cmd:
            self.message.emit("cmd", cmd)
        self.started = time.time()
        self.task = QgsProcessingAlgRunnerTask(self.alg, self.params, self.context,
                                               self.feedback)
        self.task.executed.connect(self._executed)
        QgsApplication.taskManager().addTask(self.task)
        return True

    def cancel(self):
        self.feedback.cancel()

    def _executed(self, ok, results):
        results = dict(results or {})
        if ok:
            self._load_results()
            self._add_history(results)
            self.message.emit("ok", u"Xong sau %.1f giây." % (time.time() - (self.started or time.time())))
        else:
            self.message.emit("bad", u"Thuật toán dừng do lỗi – xem các dòng phía trên.")
        self.finished.emit(bool(ok), results)

    def _load_results(self):
        if not self.context.layersToLoadOnCompletion():
            return
        try:
            from processing.gui.Postprocessing import handleAlgorithmResults
        except ImportError:
            self.message.emit("warn", u"Không nạp được lớp kết quả: thiếu plugin Processing.")
            return
        try:
            handleAlgorithmResults(self.alg, self.context, feedback=self.feedback,
                                   parameters=self.params)
        except TypeError:
            handleAlgorithmResults(self.alg, self.context, self.feedback)

    def _add_history(self, results):
        try:
            from qgis.gui import QgsGui
            details = {
                "python_command": self.python_command(),
                "algorithm_id": self.alg.id(),
                "parameters": self.alg.asMap(self.params, self.context)
                if hasattr(self.alg, "asMap") else {},
                "results": {k: (v if isinstance(v, (str, int, float, bool)) else str(v))
                            for k, v in results.items()},
            }
            proc = self.qgis_process_command()
            if proc:
                details["process_command"] = proc
            QgsGui.historyProviderRegistry().addEntry("processing", details)
        except Exception:
            pass                                  # lich su chi la phu

