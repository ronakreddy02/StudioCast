
from dataclasses import dataclass, field
from math import isfinite
from uuid import UUID, uuid4

@dataclass
class MediaAsset:

    name :str
    source_path : str
    duration : float
    id : UUID = field(default_factory=uuid4)


    def __post_init__(self):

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