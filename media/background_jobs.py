"""Run media processing jobs on a worker thread."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from queue import Queue
import subprocess
from threading import Event, Lock, Thread
from typing import TYPE_CHECKING, Callable
from uuid import UUID, uuid4

from domain.media_asset import MediaAsset
if TYPE_CHECKING:
    from media.media_processing import MediaProcessingService


class MediaJobType(str, Enum):

    PROXY = "proxy"
    WAVEFORM = "waveform"
    FILMSTRIP = "filmstrip"


class MediaJobStatus(str, Enum):

    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


@dataclass(frozen=True)
class MediaJobInfo:

    id: UUID
    job_type: MediaJobType
    source_path: str
    output_path: str
    status: MediaJobStatus
    progress: int
    error: str | None


@dataclass
class MediaJob:
    """A job's shared state, safe to inspect from the UI thread."""

    media_asset: MediaAsset
    job_type: MediaJobType
    output_path: Path
    id: UUID = field(default_factory=uuid4)

    _status: MediaJobStatus = field(default=MediaJobStatus.QUEUED, init=False)

    _progress: int = field(default=0, init=False)

    _error: str | None = field(default=None, init=False)

    _process: subprocess.Popen[str] | None = field(default=None, init=False, repr=False)

    _cancel_event: Event = field(default_factory=Event, init=False, repr=False)

    _done_event: Event = field(default_factory=Event, init=False, repr=False)

    _lock: Lock = field(default_factory=Lock, init=False, repr=False)

    def snapshot(self) -> MediaJobInfo:

        with self._lock:
            return MediaJobInfo(
                id=self.id,
                job_type=self.job_type,
                source_path=self.media_asset.source_path,
                output_path=str(self.output_path),
                status=self._status,
                progress=self._progress,
                error=self._error,
            )
        

    def cancel(self) -> None:

        self._cancel_event.set()

        with self._lock:
            process = self._process

        if process is not None and process.poll() is None:

            try:
                process.terminate()

            except OSError:
                pass

    def wait(self, timeout: float | None = None) -> bool:

        return self._done_event.wait(timeout)

    def _set_status(self, status: MediaJobStatus, error: str | None = None) -> None:

        with self._lock:
            self._status = status
            self._error = error

    def _set_progress(self, progress: int) -> None:

        with self._lock:
            self._progress = max(0, min(100, progress))

    def _set_process(self, process: subprocess.Popen[str] | None) -> None:

        with self._lock:
            self._process = process


class MediaJobQueue:
    """Process one media job at a time away from the GUI thread."""

    def __init__(
            
        self,
        processor: MediaProcessingService | None = None,
        on_update: Callable[[MediaJobInfo], None] | None = None,
    ) -> None:
        
        if processor is None:
            from media.media_processing import MediaProcessingService

            processor = MediaProcessingService()
        self.processor = processor
        self.on_update = on_update

        self._jobs: Queue[MediaJob | None] = Queue()
        self._known_jobs: list[MediaJob] = []

        self._lock = Lock()
        self._closed = False

        self._worker = Thread(target=self._run, name="StudioCastMediaJobs", daemon=True)
        self._worker.start()

    def submit(
            
        self,
        media_asset: MediaAsset,
        job_type: MediaJobType,
        output_path: str | Path | None = None,
    ) -> MediaJob:
        
        if not isinstance(media_asset, MediaAsset):
            raise TypeError("media_asset must be a MediaAsset")
        
        if not isinstance(job_type, MediaJobType):
            raise TypeError("job_type must be a MediaJobType")
        
        if output_path is None:
            output_path = self.processor.output_path_for(media_asset, job_type)

        job = MediaJob(media_asset, job_type, Path(output_path))

        with self._lock:
            if self._closed:
                raise RuntimeError("The media job queue is closed")
            self._known_jobs.append(job)
            self._jobs.put(job)
        self._notify(job)

        return job

    def cancel(self, job: MediaJob) -> None:

        if not isinstance(job, MediaJob):
            raise TypeError("job must be a MediaJob")
        job.cancel()
        self._notify(job)

    def close(self, cancel_pending: bool = True, wait: bool = True) -> None:

        with self._lock:

            if self._closed:
                return
            self._closed = True

            if cancel_pending:
                for job in self._known_jobs:

                    if not job._done_event.is_set():
                        job.cancel()

            # The window can close while the active job is finishing. Stop UI
            # notifications before allowing its Qt signal owner to be deleted.
            self.on_update = None

            self._jobs.put(None)

        if wait:
            self._worker.join()

    def _run(self) -> None:

        while True:
            job = self._jobs.get()

            try:
                if job is None:
                    return
                
                if job._cancel_event.is_set():
                    job._set_status(MediaJobStatus.CANCELLED)
                    job._done_event.set()
                    self._notify(job)
                    continue

                job._set_status(MediaJobStatus.RUNNING)
                self._notify(job)

                try:
                    self.processor.process(
                        job,
                        self._progress_for(job),
                        job._set_process,
                    )

                    if job._cancel_event.is_set():
                        job._set_status(MediaJobStatus.CANCELLED)

                    else:
                        job._set_progress(100)

                        job._set_status(MediaJobStatus.COMPLETED)

                except Exception as error:
                    
                    if job._cancel_event.is_set():
                        job._set_status(MediaJobStatus.CANCELLED)

                    else:

                        job._set_status(MediaJobStatus.FAILED, str(error))

                finally:

                    job._done_event.set()
                    self._notify(job)

            finally:
                self._jobs.task_done()

    def _progress_for(self, job: MediaJob) -> Callable[[int], None]:

        def update(progress: int) -> None:

            if job._cancel_event.is_set():

                return
            
            job._set_progress(progress)

            self._notify(job)

        return update

    def _notify(self, job: MediaJob) -> None:
        with self._lock:
            if self.on_update is not None:
                self.on_update(job.snapshot())


class JobCancelled(Exception):
    """Raised when a running processing job is cancelled."""
