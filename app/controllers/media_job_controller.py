"""Bridge media job updates to the Qt application thread."""

from pathlib import Path

from PySide6.QtCore import QObject, Signal

from domain.media_asset import MediaAsset
from media.background_jobs import MediaJob, MediaJobQueue, MediaJobType


class MediaJobController(QObject):
    
    job_updated = Signal(object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.queue = MediaJobQueue(on_update=self.job_updated.emit)

    def submit(
        self,
        media_asset: MediaAsset,
        job_type: MediaJobType,
        output_path: str | Path | None = None,
    ) -> MediaJob:
        return self.queue.submit(media_asset, job_type, output_path)

    def cancel(self, job: MediaJob) -> None:
        self.queue.cancel(job)

    def close(self, wait: bool = True) -> None:
        self.queue.close(wait=wait)
