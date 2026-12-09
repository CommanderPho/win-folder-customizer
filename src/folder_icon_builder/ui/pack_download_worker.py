"""Background worker for free pack downloads."""

from __future__ import annotations

from PySide6.QtCore import QObject, QThread, Signal


class PackDownloadWorker(QObject):
    progress = Signal(str)
    finished = Signal(int)  # number of packs installed
    failed = Signal(str)

    def __init__(self, *, force: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.force = force

    def run(self) -> None:
        try:
            from folder_icon_builder.core.pack_download import download_free_packs

            paths = download_free_packs(
                force=self.force,
                progress=lambda msg: self.progress.emit(msg),
            )
            self.finished.emit(len(paths))
        except Exception as exc:  # noqa: BLE001 — surface to UI
            self.failed.emit(str(exc))


def start_pack_download(*, force: bool = False, parent=None) -> tuple[QThread, PackDownloadWorker]:
    thread = QThread(parent)
    worker = PackDownloadWorker(force=force)
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.finished.connect(thread.quit)
    worker.failed.connect(thread.quit)
    worker.finished.connect(worker.deleteLater)
    worker.failed.connect(worker.deleteLater)
    thread.finished.connect(thread.deleteLater)
    return thread, worker
