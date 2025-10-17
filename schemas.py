from typing import List, Dict, Optional, Any, Union
from pydantic import BaseModel
from enum import Enum
from models import SearchResponse, SearchResult, SearchSource, DocumentChunk

class SearchSource(str, Enum):
    WEB = "web"
    DOCUMENT = "document"

class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str
    source: str = "serper"
    relevance_score: float = 0.0
    metadata: Dict[str, Any] = {}

class DocumentChunk(BaseModel):
    content: str
    source: str
    page: Optional[int] = None
    metadata: Dict[str, Any] = {}

class SearchResponse(BaseModel):
    query: str
    results: List[SearchResult]
    summary: Optional[str] = None
    source: SearchSource = SearchSource.WEB
    document_chunks: List[DocumentChunk] = []

__all__ = ['SearchResponse', 'SearchResult', 'SearchSource', 'DocumentChunk']