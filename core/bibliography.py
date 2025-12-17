from typing import List, Dict, Optional
import json
from dataclasses import dataclass, asdict, field

@dataclass
class Source:
    title: str
    author: str = "Unknown"
    year: str = "n.d."
    url: Optional[str] = None
    doi: Optional[str] = None
    citations: int = 0
    type: str = "work" # 'work', 'paper', 'book', 'web'
    pdf_url: Optional[str] = None
    annas_archive_link: Optional[str] = None
    scholar_link: Optional[str] = None
    selected: bool = True
    id: str = field(default_factory=str) # Unique ID (e.g. DOI or sanitized title)

    def __post_init__(self):
        # Generate ID if missing
        if not self.id:
            if self.doi:
                self.id = self.doi
            else:
                # Simple slug from title
                slug = "".join(c for c in self.title if c.isalnum()).lower()
                self.id = f"{slug[:30]}_{self.year}"

class Bibliography:
    def __init__(self, sources: List[dict] = None):
        self.sources: Dict[str, Source] = {}
        if sources:
            for s in sources:
                self.add_source(s)

    def add_source(self, metadata: dict) -> bool:
        """
        Adds a source if it doesn't already exist.
        Returns True if added, False if duplicate.
        """
        # Create temp source to generate ID
        try:
            # Filter keys that match Source fields
            valid_keys = Source.__annotations__.keys()
            filtered_data = {k: v for k, v in metadata.items() if k in valid_keys}
            
            # Use 'url' as primary link if present
            if 'url' in metadata and 'url' not in filtered_data:
                 filtered_data['url'] = metadata['url']

            new_source = Source(**filtered_data)
            
            if new_source.id in self.sources:
                return False
            
            self.sources[new_source.id] = new_source
            return True
        except Exception as e:
            print(f"[Bibliography] Error adding source: {e}")
            return False

    def remove_source(self, source_id: str):
        if source_id in self.sources:
            del self.sources[source_id]

    def get_list(self) -> List[dict]:
        """Returns list of dicts for serialization/state"""
        return [asdict(s) for s in self.sources.values()]
        
    def count(self) -> int:
        return len(self.sources)

    def to_json(self) -> str:
        return json.dumps(self.get_list(), indent=2)
