import re

from dataclasses import dataclass, field
from uuid import UUID, uuid4
from math import isfinite



@dataclass
class Marker:

    name: str
    position: float
    color: str = "yellow"
    description: str = ""
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:

        if not isinstance(self.name,str):
            raise TypeError("marker name must be a string")

        if not self.name.strip():
            raise ValueError("marker name cannot be empty")

        self.name = self.name.strip()

        if not isinstance(self.position,(int,float)) or isinstance(self.position, bool):
            raise TypeError("marker position must be a number")

        if not isfinite(self.position):
            raise ValueError("marker position must be finite")

        if self.position < 0:
            raise ValueError("marker position cannot be negative")
        self.position = float(self.position)

        predefined_colors = {
            "red","yellow","green","blue","white","black"
        }

        if not isinstance(self.color, str):
            raise TypeError("marker color must be a string")

        normalized_color = self.color.lower()

        if normalized_color in predefined_colors:
            self.color = normalized_color

        elif re.fullmatch(r"#[0-9A-Fa-f]{6}", self.color):
            self.color = self.color.upper()

        else:
            raise ValueError("invalid marker color")

        if not isinstance(self.description,str):
            raise TypeError("marker description must be a string")

        if len(self.description) > 200:
            raise ValueError("marker description cannot exceed 200 characters")

        if not isinstance(self.id,UUID):
            raise TypeError("marker ID must be a UUID")

        

        
