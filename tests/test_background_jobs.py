from threading import Event, current_thread

from domain.media_asset import MediaAsset
from media.background_jobs import (
    MediaJobQueue,
    MediaJobStatus,
    MediaJobType,
)


class CompletingProcessor:
    def __init__(self):
        self.thread_name = None

    def output_path_for(self, media_asset, job_type):
        return "cache/output"

    def process(self, job, report_progress, set_process):
        self.thread_name = current_thread().name
        report_progress(40)


class FailingProcessor(CompletingProcessor):
    def process(self, job, report_progress, set_process):
        raise RuntimeError("FFmpeg could not decode this file")


class WaitingProcessor(CompletingProcessor):
    def __init__(self, started, release):
        super().__init__()
        self.started = started
        self.release = release

    def process(self, job, report_progress, set_process):
        self.started.set()
        self.release.wait(2)
        report_progress(40)


def make_asset():
    return MediaAsset("Lesson", "lesson.mp4", 10.0)


# 1. Run a job on the worker and report progress changes
def test_queue_runs_job_off_thread_and_reports_progress(tmp_path):
    processor = CompletingProcessor()
    updates = []
    queue = MediaJobQueue(processor, updates.append)
    job = queue.submit(make_asset(), MediaJobType.PROXY, tmp_path / "proxy.mp4")

    assert job.wait(2)
    queue.close()

    assert processor.thread_name == "StudioCastMediaJobs"
    assert job.snapshot().status is MediaJobStatus.COMPLETED
    assert job.snapshot().progress == 100
    assert any(update.progress == 40 for update in updates)
    assert updates[-1].status is MediaJobStatus.COMPLETED


# 2. Keep an FFmpeg failure on the job instead of stopping the queue
def test_queue_reports_job_failure(tmp_path):
    queue = MediaJobQueue(FailingProcessor())
    job = queue.submit(make_asset(), MediaJobType.PROXY, tmp_path / "proxy.mp4")

    assert job.wait(2)
    queue.close()

    assert job.snapshot().status is MediaJobStatus.FAILED
    assert job.snapshot().error == "FFmpeg could not decode this file"


# 3. Cancel a waiting job before it starts
def test_queue_cancels_pending_job(tmp_path):
    started = Event()
    release = Event()
    queue = MediaJobQueue(WaitingProcessor(started, release))
    first = queue.submit(make_asset(), MediaJobType.PROXY, tmp_path / "one.mp4")
    assert started.wait(2)
    second = queue.submit(make_asset(), MediaJobType.WAVEFORM, tmp_path / "two.json")

    queue.cancel(second)
    release.set()
    assert first.wait(2)
    assert second.wait(2)
    queue.close()

    assert first.snapshot().status is MediaJobStatus.COMPLETED
    assert second.snapshot().status is MediaJobStatus.CANCELLED


# 4. Stop a running processor when its job is cancelled
def test_queue_cancels_running_job(tmp_path):
    started = Event()
    release = Event()

    class CancellableProcessor(CompletingProcessor):
        def process(self, job, report_progress, set_process):
            started.set()
            while not job._cancel_event.wait(0.01):
                pass
            report_progress(40)

    queue = MediaJobQueue(CancellableProcessor())
    job = queue.submit(make_asset(), MediaJobType.FILMSTRIP, tmp_path / "frames")
    assert started.wait(2)

    queue.cancel(job)
    assert job.wait(2)
    queue.close()

    assert job.snapshot().status is MediaJobStatus.CANCELLED
