from dataclasses import dataclass, field
from uuid import UUID, uuid4
from datetime import datetime, timezone
from domain.media_asset import MediaAsset
from domain.timeline import Timeline



@dataclass
class Project:

    name: str
    modified_at: datetime = field(init=False)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    id: UUID = field(default_factory=uuid4)

    media_assets: list[MediaAsset] = field(default_factory=list)
    timeline:Timeline = field(default_factory=Timeline)
    


    def __post_init__(self) -> None:
        if not isinstance(self.name,str):
            raise TypeError("Name msut be a String")

        if not self.name.strip():
            raise ValueError("Project name must not be Empty or Whitespace")
        
        self.modified_at = self.created_at 
    
    def add_media_asset(self, media_asset: MediaAsset) -> None:

        if not isinstance(media_asset, MediaAsset):
            raise TypeError("media_asset must be MediaAsset")

        if any(asset.id == media_asset.id for asset in self.media_assets):
            raise ValueError("MediaAsset already exists in this Project")

        self.media_assets.append(media_asset)
        self.modified_at = datetime.now(timezone.utc)

    

