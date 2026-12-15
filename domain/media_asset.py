
from dataclasses import dataclass, field
from math import isfinite
from uuid import UUID, uuid4

@dataclass
class MediaAsset:

    name :str
    source_path : str
    duration : float
    id : UUID = field(default_factory=uuid4)
    width: int | None = None
    height: int | None = None
    frame_rate: float | None = None
    video_codec: str | None = None
    audio_codec: str | None = None
    audio_channels: int | None = None
    audio_sample_rate: int | None = None
    sync_offset_seconds: float = 0.0
    sync_offset_applied: bool = False


    def __post_init__(self) -> None:

        if not isinstance(self.name,str):
            raise TypeError("name must be string")

        if not self.name.strip():
            raise ValueError("name must not contain Whitespace=only or empty")
        
        if not isinstance(self.source_path,str):
            raise TypeError("source path must be strinśg")

        if not self.source_path.strip():
            raise ValueError("sourve path should not be empty or whitespace-only")

        if not isinstance(self.duration,(int,float)) or isinstance(self.duration,bool):
            raise TypeError("duration must be numeric")

        if not isfinite(self.duration,) or self.duration < 0:
            raise ValueError("duration must be finite and non negative value")

        for name in ("width", "height", "audio_channels", "audio_sample_rate"):
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, int) or isinstance(value, bool) or value <= 0
            ):
                raise ValueError(f"{name} must be a positive integer")

        if self.frame_rate is not None and (
            not isinstance(self.frame_rate, (int, float))
            or isinstance(self.frame_rate, bool)
            or not isfinite(self.frame_rate)
            or self.frame_rate <= 0
        ):
            raise ValueError("frame_rate must be a positive finite number")

        if (
            not isinstance(self.sync_offset_seconds, (int, float))
            or isinstance(self.sync_offset_seconds, bool)
            or not isfinite(self.sync_offset_seconds)
        ):
            raise ValueError("sync_offset_seconds must be a finite number")

        if not isinstance(self.sync_offset_applied, bool):
            raise TypeError("sync_offset_applied must be a bool")

        for name in ("video_codec", "audio_codec"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{name} must be a non-empty string")
