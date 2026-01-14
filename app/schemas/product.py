from pydantic import BaseModel
from typing import Optional, List, Any

class ProductBase(BaseModel):
    name: str
    price: Optional[str] = None
    image_url: Optional[str] = None
    source_url: Optional[str] = None
    local_path: Optional[str] = None

class SearchResult(BaseModel):
    id: int
    name: str
    price: Optional[str] = "N/A"
    score: float
    image_url: Optional[str] = None

class SearchResponse(BaseModel):
    query: str
    type: str
    results: List[SearchResult]

class IndexStats(BaseModel):
    total_scanned: int
    new_downloads: int
    indexed_count: int
