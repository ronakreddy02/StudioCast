"""Coordinate project files and background media probing for the UI."""

from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal, Slot

from domain.project import Project
from media.importer import MediaImporter
from storage.project_store import load_project, save_project


class _ImportWorker(QObject):
    imported = Signal(object)
    prepared = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, paths: list[str], project: Project | None) -> None:
        super().__init__()
        self.paths = paths
        self.project = project

    @Slot()
    def run(self) -> None:
        importer = MediaImporter()
        try:
            for path in self.paths:
                if self.project is None:
                    self.prepared.emit(importer.probe_media(path))
                else:
                    self.imported.emit(importer.import_media(path, self.project))
        except Exception as error:
            self.failed.emit(str(error))
        finally:
            self.finished.emit()


class ProjectController(QObject):
    """Own the active project and keep FFprobe work off the UI thread."""

    media_imported = Signal(object)
    media_prepared = Signal(object)
    import_failed = Signal(str)
    import_finished = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.project = Project("Untitled Project")
        self.file_path: Path | None = None
        self._thread: QThread | None = None
        self._worker: _ImportWorker | None = None

    def new_project(self, name: str = "Untitled Project") -> None:
        self.project = Project(name)
        self.file_path = None

    def open_project(self, path: str | Path) -> Project:
        project = load_project(path)
        self.project = project
        self.file_path = Path(path)
        return project

    def save(self, path: str | Path | None = None) -> Path:
        target = Path(path) if path is not None else self.file_path
        if target is None:
            raise ValueError("Choose a location for the project file first")
        save_project(self.project, target)
        self.file_path = target
        return target

    def import_files(self, paths: list[str]) -> None:
        self._start_media_worker(paths, self.project)

    def prepare_files(self, paths: list[str]) -> None:
        """Probe files for cache generation without adding them to the project."""
        self._start_media_worker(paths, None)

    def _start_media_worker(self, paths: list[str], project: Project | None) -> None:
        if self._thread is not None:
            raise RuntimeError("Media import is already running")
        self._thread = QThread(self)
        self._worker = _ImportWorker(paths, project)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.imported.connect(self.media_imported)
        self._worker.prepared.connect(self.media_prepared)
        self._worker.failed.connect(self.import_failed)
        self._worker.finished.connect(self.import_finished)
        self._worker.finished.connect(self._thread.quit)
        self._thread.finished.connect(self._clear_import)
        self._thread.start()

    @Slot()
    def _clear_import(self) -> None:
        if self._worker is not None:
            self._worker.deleteLater()
        if self._thread is not None:
            self._thread.deleteLater()
        self._worker = None
        self._thread = None
