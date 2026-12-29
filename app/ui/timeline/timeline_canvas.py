import json
from pathlib import Path

from PySide6.QtCore import Qt, QRect, QRectF, Signal, QPointF
from PySide6.QtGui import QMouseEvent, QPaintEvent, QWheelEvent
from PySide6.QtGui import QPainter, QColor, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from domain.timeline import Timeline
from domain.clip import Clip
from domain.track import Track
from app.ui.timeline.timeline_coordinates import pixel_to_time, time_to_pixel


class TimelineCanvas(QWidget):

    playhead_changed = Signal(float)
    clip_edit_requested = Signal(str, object, object, object, float)
    wheel_scroll_requested = Signal(int)
    pan_requested = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.setMinimumHeight(300)
        self.setMouseTracking(True)
        self.pixels_per_second = 100.0
        self.scroll_offset = 0.0
        self.timeline: Timeline | None = None
        self.playhead_position = 0.0
        self.filmstrip_frames: dict[str, list[QPixmap]] = {}
        self.waveform_peaks: dict[str, list[float]] = {}
        self.selected_clips: set[object] = set()
        self._rubber_band_start: QPointF | None = None
        self._rubber_band_end: QPointF | None = None
        self._drag_action: str | None = None
        self._drag_track: Track | None = None
        self._drag_target_track: Track | None = None
        self._drag_clip: Clip | None = None
        self._drag_start_time = 0.0
        self._drag_value = 0.0
        self._drag_initial_value = 0.0
        self._drag_current_y = 0.0
        self._pan_last_x: float | None = None

    def set_view(self, pixels_per_second: float, scroll_offset: float) -> None:
        self.pixels_per_second = pixels_per_second
        self.scroll_offset = scroll_offset
        self.update()

    def set_playhead_position(self, position: float) -> None:
        self.playhead_position = max(0.0, position)
        self.update()

    def set_timeline(self, timeline: Timeline) -> None:
        self.timeline = timeline
        self.selected_clips.clear()
        self._rubber_band_start = None
        self._rubber_band_end = None
        self._load_preview_assets(timeline)
        self.update()

    def _load_preview_assets(self, timeline: Timeline) -> None:
        # Load cached images and peaks before painting clips on screen.
        for track in timeline.tracks:
            for clip in track.clips:
                source_path = Path(clip.media_asset.source_path)
                asset_key = str(source_path)
                cache_root = source_path.parent / ".studiocast" / "cache"

                if asset_key not in self.filmstrip_frames or not self.filmstrip_frames[asset_key]:
                    filmstrip_dir = cache_root / "filmstrips" / source_path.stem
                    frames = []
                    if filmstrip_dir.is_dir():
                        for frame_path in sorted(filmstrip_dir.glob("frame_*.jpg")):
                            pixmap = QPixmap(str(frame_path))
                            if not pixmap.isNull():
                                frames.append(pixmap.scaled(
                                    116,
                                    52,
                                    Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.FastTransformation,
                                ))
                    self.filmstrip_frames[asset_key] = frames

                if asset_key not in self.waveform_peaks or not self.waveform_peaks[asset_key]:
                    waveform_path = (
                        cache_root / "waveforms" / f"{source_path.stem}.waveform.json"
                    )
                    peaks: list[float] = []
                    try:
                        data = json.loads(waveform_path.read_text(encoding="utf-8"))
                        if isinstance(data, dict) and isinstance(data.get("peaks"), list):
                            peaks = [float(peak) for peak in data["peaks"]]
                    except (OSError, ValueError, TypeError):
                        pass
                    self.waveform_peaks[asset_key] = peaks

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#252526"))

        if self.timeline is None:
            painter.end()
            return

        track_height = 60
        track_spacing = 2
        for track_index, track in enumerate(self.timeline.tracks):
            track_y = track_index * (track_height + track_spacing)
            if track_y + track_height < 0 or track_y > self.height():
                continue
            row_color = QColor("#292d32" if track_index % 2 == 0 else "#24282d")
            if track.is_muted:
                row_color = QColor("#202124")
            painter.fillRect(0, track_y, self.width(), track_height, row_color)
            painter.setPen(QPen(QColor("#3a3f45"), 1))
            painter.drawLine(0, track_y + track_height, self.width(), track_y + track_height)

            for clip in track.clips:
                clip_x = time_to_pixel(
                    clip.timeline_position,
                    self.pixels_per_second,
                    self.scroll_offset,
                )
                clip_width = clip.duration * self.pixels_per_second
                if clip_x + clip_width < 0 or clip_x > self.width():
                    continue

                clip_rect = QRect(
                    int(clip_x), track_y + 3, max(1, int(clip_width)), track_height - 6
                )
                fill = QColor("#315f7b" if clip.media_asset.audio_codec else "#3e6e91")
                if clip.id in self.selected_clips:
                    fill = QColor("#477e9e")
                painter.fillRect(clip_rect, fill)
                painter.setPen(QPen(
                    QColor("#f3d36b" if clip.id in self.selected_clips else "#7fb5d5"),
                    2 if clip.id in self.selected_clips else 1,
                ))
                painter.drawRect(clip_rect)

                painter.save()
                painter.setClipRect(clip_rect.adjusted(2, 2, -2, -2))
                asset_key = str(Path(clip.media_asset.source_path))
                if clip.media_asset.width and self.filmstrip_frames.get(asset_key):
                    self._draw_filmstrip(painter, clip, clip_x, track_y, asset_key)
                if clip.media_asset.audio_codec and self.waveform_peaks.get(asset_key):
                    self._draw_waveform(painter, clip, clip_x, track_y, asset_key)
                painter.fillRect(
                    clip_rect.x() + 3,
                    clip_rect.y() + 2,
                    min(180, clip_rect.width() - 4),
                    15,
                    QColor(20, 24, 28, 190),
                )
                painter.setPen(QColor("white"))
                painter.drawText(
                    clip_rect.adjusted(6, 2, -4, -2),
                    Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
                    clip.media_asset.name,
                )
                painter.restore()

        if self._rubber_band_start is not None and self._rubber_band_end is not None:
            band = QRectF(self._rubber_band_start, self._rubber_band_end).normalized()
            painter.fillRect(band, QColor(75, 145, 185, 55))
            painter.setPen(QPen(QColor("#75b7d5"), 1, Qt.PenStyle.DashLine))
            painter.drawRect(band)

        if self._drag_action == "move" and self._drag_clip is not None:
            preview_x = time_to_pixel(
                self._drag_value, self.pixels_per_second, self.scroll_offset
            )
            target_index = self.timeline.tracks.index(self._drag_target_track)
            preview_y = target_index * (track_height + track_spacing) + 3
            preview_width = self._drag_clip.duration * self.pixels_per_second
            painter.setPen(QPen(QColor("#f3d36b"), 2, Qt.PenStyle.DashLine))
            painter.setBrush(QColor(90, 145, 175, 100))
            painter.drawRect(QRectF(preview_x, preview_y, preview_width, track_height - 6))

        playhead_x = int(
            time_to_pixel(
                self.playhead_position,
                self.pixels_per_second,
                self.scroll_offset,
            )
        )
        painter.setPen(QPen(QColor("#ff5b62"), 2))
        painter.drawLine(playhead_x, 0, playhead_x, self.height())
        painter.end()

    def _draw_filmstrip(
        self, painter: QPainter, clip: Clip, clip_x: float, track_y: int, asset_key: str
    ) -> None:
        frames = self.filmstrip_frames.get(asset_key, [])
        if not frames:
            return
        source_time = clip.source_in
        while source_time < clip.source_out:
            offset = source_time - clip.source_in
            x = int(clip_x + offset * self.pixels_per_second)
            frame = frames[(int(source_time // 10)) % len(frames)]
            painter.drawPixmap(x, track_y + 4, frame)
            source_time = (int(source_time // 10) + 1) * 10

    def _draw_waveform(
        self, painter: QPainter, clip: Clip, clip_x: float, track_y: int, asset_key: str
    ) -> None:
        peaks = self.waveform_peaks.get(asset_key, [])
        if not peaks:
            return
        clip_width = max(1, int(clip.duration * self.pixels_per_second))
        has_video = bool(clip.media_asset.width)
        middle_y = track_y + (48 if has_video else 34)
        amplitude_height = 7 if has_video else 13
        painter.setPen(QPen(QColor("#a9d7b0"), 1))
        for column in range(max(0, int(-clip_x)), min(clip_width, self.width() - int(clip_x))):
            source_time = clip.source_in + column / self.pixels_per_second
            peak_index = min(len(peaks) - 1, int(source_time / clip.media_asset.duration * len(peaks)))
            half_height = int(min(1.0, max(0.0, peaks[peak_index])) * amplitude_height)
            x = int(clip_x) + column
            painter.drawLine(x, middle_y - half_height, x, middle_y + half_height)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        point = event.position()
        if event.button() == Qt.MouseButton.MiddleButton:
            self._pan_last_x = point.x()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton and self.timeline is not None:
            position = pixel_to_time(
                point.x(), self.pixels_per_second, self.scroll_offset
            )
            hit = self._clip_at(point.x(), point.y())
            if hit is None and event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self._pan_last_x = point.x()
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                event.accept()
                return
            if hit is None:
                self._rubber_band_start = point
                self._rubber_band_end = point
                self.selected_clips.clear()
                self.playhead_changed.emit(position)
            else:
                track, clip, clip_x, clip_width = hit
                # Keep the edit point under the mouse before starting a clip edit.
                self.playhead_changed.emit(position)
                self.selected_clips = {clip.id}
                edge = 7.0
                if abs(point.x() - clip_x) <= edge:
                    self._drag_action = "trim_left"
                    self._drag_value = clip.source_in
                elif abs(point.x() - (clip_x + clip_width)) <= edge:
                    self._drag_action = "trim_right"
                    self._drag_value = clip.source_out
                else:
                    self._drag_action = "move"
                    self._drag_value = clip.timeline_position
                    self._drag_target_track = track
                self._drag_track = track
                self._drag_clip = clip
                self._drag_start_time = position
                self._drag_initial_value = self._drag_value
                self._drag_current_y = point.y()
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        point = event.position()
        if self._pan_last_x is not None:
            self.pan_requested.emit(round(self._pan_last_x - point.x()))
            self._pan_last_x = point.x()
        elif self._rubber_band_start is not None:
            self._rubber_band_end = point
            self._update_rubber_selection()
            self.update()
        elif self._drag_action is not None and self._drag_clip is not None:
            current_time = pixel_to_time(
                point.x(), self.pixels_per_second, self.scroll_offset
            )
            delta = current_time - self._drag_start_time
            if self._drag_action == "move":
                self._drag_value = self._snap_time(
                    max(0.0, self._drag_clip.timeline_position + delta),
                    self._drag_clip,
                )
                if self.timeline is not None:
                    target_index = int(point.y() // 62)
                    if 0 <= target_index < len(self.timeline.tracks):
                        self._drag_target_track = self.timeline.tracks[target_index]
                self._drag_current_y = point.y()
            elif self._drag_action == "trim_left":
                new_source_in = (
                    self._drag_clip.source_in
                    + current_time
                    - self._drag_clip.timeline_position
                )
                self._drag_value = self._snap_time(
                    min(self._drag_clip.source_out - 0.01,
                        max(0.0, new_source_in)),
                    self._drag_clip,
                    source_range="left",
                )
            else:
                new_source_out = (
                    self._drag_clip.source_in
                    + current_time
                    - self._drag_clip.timeline_position
                )
                self._drag_value = self._snap_time(
                    min(self._drag_clip.media_asset.duration,
                        max(self._drag_clip.source_in + 0.01, new_source_out)),
                    self._drag_clip,
                    source_range="right",
                )
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._pan_last_x is not None and event.button() in (
            Qt.MouseButton.MiddleButton, Qt.MouseButton.LeftButton
        ):
            self._pan_last_x = None
            self.unsetCursor()
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            if self._drag_action is not None:
                if self._drag_clip is not None and self._drag_track is not None:
                    changed = abs(self._drag_value - self._drag_initial_value) > (
                        1.0 / self.pixels_per_second
                    )
                    track_changed = (
                        self._drag_action == "move"
                        and self._drag_target_track is not self._drag_track
                    )
                    if changed or track_changed:
                        self.clip_edit_requested.emit(
                            self._drag_action,
                            self._drag_track,
                            self._drag_target_track,
                            self._drag_clip,
                            self._drag_value,
                        )
                self._drag_action = None
                self._drag_clip = None
                self._drag_track = None
                self._drag_target_track = None
            self._rubber_band_start = None
            self._rubber_band_end = None
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        # Use the mouse wheel to pan through time without changing zoom.
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta:
            self.wheel_scroll_requested.emit(-delta)
            event.accept()
            return
        super().wheelEvent(event)

    def _clip_at(
        self, x: float, y: float
    ) -> tuple[Track, Clip, float, float] | None:
        if self.timeline is None:
            return None
        track_index = int(y // 62)
        if track_index < 0 or track_index >= len(self.timeline.tracks):
            return None
        track = self.timeline.tracks[track_index]
        for clip in track.clips:
            clip_x = time_to_pixel(
                clip.timeline_position, self.pixels_per_second, self.scroll_offset
            )
            clip_width = clip.duration * self.pixels_per_second
            if clip_x <= x <= clip_x + clip_width and y <= track_index * 62 + 60:
                return track, clip, clip_x, clip_width
        return None

    def _snap_time(
        self, position: float, moving_clip: Clip, source_range: str = ""
    ) -> float:
        if self.timeline is None:
            return position
        targets: list[float] = [self.playhead_position]
        for track in self.timeline.tracks:
            for clip in track.clips:
                if clip is not moving_clip:
                    targets.extend((clip.timeline_position, clip.timeline_end))
        threshold = 8.0 / self.pixels_per_second
        if source_range:
            edge = moving_clip.timeline_position + (
                position - moving_clip.source_in
            )
            nearby_edges = [target for target in targets if abs(target - edge) <= threshold]
            if nearby_edges:
                target = float(min(nearby_edges, key=lambda item: abs(item - edge)))
                return float(
                    moving_clip.source_in + target - moving_clip.timeline_position
                )
            return position
        nearby = [target for target in targets if abs(target - position) <= threshold]
        return float(min(nearby, key=lambda target: abs(target - position))) if nearby else position

    def _update_rubber_selection(self) -> None:
        if self.timeline is None or self._rubber_band_start is None or self._rubber_band_end is None:
            return
        band = QRectF(self._rubber_band_start, self._rubber_band_end).normalized()
        self.selected_clips.clear()
        for track_index, track in enumerate(self.timeline.tracks):
            track_y = track_index * 62
            if not band.intersects(QRectF(0, track_y, self.width(), 60)):
                continue
            for clip in track.clips:
                clip_x = time_to_pixel(
                    clip.timeline_position, self.pixels_per_second, self.scroll_offset
                )
                clip_rect = QRectF(clip_x, track_y + 3,
                                   clip.duration * self.pixels_per_second, 54)
                if band.intersects(clip_rect):
                    self.selected_clips.add(clip.id)
