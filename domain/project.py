from dataclasses import dataclass, field
from uuid import UUID, uuid4
from datetime import datetime, timezone


@dataclass
class Project:

    name: str
    modified_at: datetime = field(init=False)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    id: UUID = field(default_factory=uuid4)


    def __post_init__(self):
        if not isinstance(self.name,str):
            raise TypeError("Name msut be a String")

        if not self.name.strip():
            raise ValueError("Project name must not be Empty or Whitespace")
        
        self.modified_at = self.created_at 
