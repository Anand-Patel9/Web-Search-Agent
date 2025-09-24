from typing import List, Dict, Optional, Any 
from pydantic import BaseModel

class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str
    source: str = "serper"
    relevance_score: float = 0.0
    metadata: Dict[str, Any] = {} 

class SearchResponse(BaseModel):
    query: str
    results: List[SearchResult]
    summary: Optional[str] = None