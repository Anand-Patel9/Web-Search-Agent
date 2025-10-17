# search_agent.py
import aiohttp
import asyncio
import json
from typing import List, Optional, Dict, Any
import streamlit as st

# Import from models instead of schemas to avoid circular imports
from models import SearchResponse, SearchResult, SearchSource, DocumentChunk

# Available Groq models (will try in order until one works)
MODEL_OPTIONS = [
    "llama-3.1-8b-instant",      # Fast and efficient
    "llama-3.1-70b-versatile",   # More capable but slower
    "gemma2-9b-it",              # Alternative option
    "mixtral-8x7b-32768",        # Fallback option
]

class SearchAgent:
    def __init__(self):
        self.serper_api_key = st.secrets.get("SERPER_API_KEY")
        self.groq_api_key = st.secrets.get("GROQ_API_KEY")
        self.session: Optional[aiohttp.ClientSession] = None
        # Use the shared document processor from session state
        if 'document_processor' in st.session_state:
            self.document_processor = st.session_state.document_processor
        else:
            from document_processor import DocumentProcessor
            self.document_processor = DocumentProcessor()
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
     
    async def search(self, query: str, use_documents: bool = False) -> SearchResponse:
        """Perform web search OR document search with AI summary"""
        if not self.session:
            self.session = aiohttp.ClientSession()
    
        try:
            print(f"🔍 SearchAgent.search() called:")
            print(f"   - Query: '{query}'")
            print(f"   - use_documents: {use_documents}")
            print(f"   - Loaded documents: {self.document_processor.get_loaded_documents()}")
            print(f"   - Document chunks available: {sum(len(chunks) for chunks in self.document_processor.loaded_documents.values())}")
        
            if use_documents and self.document_processor.get_loaded_documents():
                print("📄 Using DOCUMENT search")
                return await self._document_search(query)
            else:
                print("🌐 Using WEB search (fallback)")
                return await self._web_search(query)
        
        except Exception as e:
            print(f"❌ Search error: {str(e)}")
            raise Exception(f"Search failed: {str(e)}")
        
    async def _web_search(self, query: str) -> SearchResponse:
        """Original web search functionality"""
        # First, perform web search
        search_results = await self._perform_web_search(query)
    
        # Then, generate AI summary using Groq
        summary = await self._generate_summary(
            query, 
            search_results, 
            search_type="web"
        )
    
        return SearchResponse(
            query=query,
            results=search_results,
            summary=summary,
            source=SearchSource.WEB
        )
    
    async def _document_search(self, query: str) -> SearchResponse:
        """Enhanced document-based search using RAG"""
        # Search in documents
        document_chunks = await self.document_processor.search_documents(query)
        
        if not document_chunks:
            return SearchResponse(
                query=query,
                results=[],
                summary=f"No relevant information found in uploaded documents for: '{query}'",
                source=SearchSource.DOCUMENT,
                document_chunks=[]
            )
        
        # Generate AI summary based on document chunks
        summary = await self._generate_summary(
            query,
            [],  # No web results for document search
            search_type="document",
            document_chunks=document_chunks
        )
        
        # Convert document chunks to search results for consistent display
        results = []
        for i, chunk in enumerate(document_chunks):
            # Create a more informative title
            source_info = f"Document: {chunk.source}"
            if chunk.page:
                source_info += f" (Page {chunk.page})"
            
            results.append(SearchResult(
                title=source_info,
                url=f"#document-{i}",
                snippet=chunk.content[:300] + "..." if len(chunk.content) > 300 else chunk.content,
                source="document",
                relevance_score=1.0 - (i * 0.1),  # Simple scoring
                metadata=chunk.metadata
            ))
        
        return SearchResponse(
            query=query,
            results=results,
            summary=summary,
            source=SearchSource.DOCUMENT,
            document_chunks=document_chunks
        )
    
    async def _perform_web_search(self, query: str) -> List[SearchResult]:
        """Original web search logic (unchanged)"""
        if not self.serper_api_key:
            raise Exception("Serper API key not configured")
        
        headers = {
            "X-API-KEY": self.serper_api_key,
            "Content-Type": "application/json"
        }
        
        payload = {
            "q": query,
            "num": 10
        }
        
        async with self.session.post(
            "https://google.serper.dev/search",
            headers=headers,
            json=payload
        ) as response:
            if response.status == 200:
                data = await response.json()
                return self._parse_serper_response(data)
            else:
                error_text = await response.text()
                raise Exception(f"Serper API error {response.status}: {error_text}")
    
    def _parse_serper_response(self, data: dict) -> List[SearchResult]:
        """Original response parsing (unchanged)"""
        results = []
        
        for item in data.get("organic", []):
            results.append(SearchResult(
                title=item.get("title", ""),
                url=item.get("link", ""),
                snippet=item.get("snippet", ""),
                source="serper",
                relevance_score=self._calculate_relevance_score(item.get("position", 0)),
                metadata={
                    "position": item.get("position", 0),
                    "date": item.get("date", ""),
                }
            ))
        
        return results
    
    def _calculate_relevance_score(self, position: int) -> float:
        """Original relevance scoring (unchanged)"""
        if position <= 3:
            return 0.9
        elif position <= 6:
            return 0.7
        elif position <= 10:
            return 0.5
        else:
            return 0.3
    
    async def _generate_summary(self, query: str, results: List[SearchResult], 
                              search_type: str = "web", 
                              document_chunks: List[DocumentChunk] = None) -> str:
        """Enhanced summary generation with user & system prompts for both web and document search"""
        if not self.groq_api_key:
            if search_type == "web":
                return self._generate_simple_summary(query, results)
            else:
                return self._generate_simple_document_summary(query, document_chunks)
        
        # Prepare context based on search type
        if search_type == "web":
            context = "\n".join([f"{i+1}. {r.title}: {r.snippet}" for i, r in enumerate(results[:3])])
            system_prompt = """You are a helpful assistant that summarizes web search results clearly and concisely.
            Focus on extracting key information, identifying patterns, and providing a comprehensive overview."""
            user_prompt = f"""
            Based on the following web search results for "{query}", provide a comprehensive summary:
            
            {context}
            
            Please provide a concise yet informative summary that:
            1. Captures the main points from the top results
            2. Highlights any consensus or conflicting information  
            3. Is written in clear, natural language
            4. Is approximately 2-3 paragraphs long
            
            Summary:
            """
        else:  # document search
            context = "\n\n".join([f"From {chunk.source}:\n{chunk.content}" for chunk in document_chunks[:3]])
            system_prompt = """You are a helpful assistant that answers questions based on uploaded documents.
            Use only the information provided in the document chunks. If the information isn't in the documents, 
            acknowledge this limitation clearly."""
            user_prompt = f"""
            Based on the following document excerpts, answer the question: "{query}"
            
            Document Content:
            {context}
            
            Please provide a comprehensive answer that:
            1. Directly addresses the question using information from the documents
            2. Cites which document the information comes from when possible
            3. If the information is incomplete or missing, clearly state this
            4. Provide a well-structured, paragraph-style answer
            
            Answer:
            """
        
        # Define headers for Groq API
        headers = {
            "Authorization": f"Bearer {self.groq_api_key}",
            "Content-Type": "application/json"
        }
        
        # Try each model in order until one works
        for model in MODEL_OPTIONS:
            try:
                payload = {
                    "messages": [
                        {
                            "role": "system",
                            "content": system_prompt
                        },
                        {
                            "role": "user",
                            "content": user_prompt
                        }
                    ],
                    "model": model,
                    "temperature": 0.3,
                    "max_tokens": 512
                }
                
                async with self.session.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        print(f"✅ Successfully used model: {model} for {search_type} search")
                        return data["choices"][0]["message"]["content"].strip()
                    else:
                        error_text = await response.text()
                        print(f"❌ Model {model} failed: {error_text}")
                        continue
                        
            except asyncio.TimeoutError:
                print(f"⏰ Model {model} timeout, trying next...")
                continue
            except Exception as e:
                print(f"❌ Model {model} exception: {str(e)}")
                continue
        
        # Fallback to simple summary
        if search_type == "web":
            return self._generate_simple_summary(query, results)
        else:
            return self._generate_simple_document_summary(query, document_chunks)
    
    def _generate_simple_summary(self, query: str, results: List[SearchResult]) -> str:
        """Original simple summary (unchanged)"""
        if not results:
            return f"No results found for '{query}'. Try broadening your search terms or checking for typos."
        
        top_results = results[:3]
        summary = f"Found {len(results)} results for '{query}'. "
        
        if top_results:
            summary += "Top results include:\n\n"
            for i, result in enumerate(top_results):
                summary += f"{i+1}. {result.title}: {result.snippet[:150]}...\n\n"
        
        return summary
    
    def _generate_simple_document_summary(self, query: str, document_chunks: List[DocumentChunk]) -> str:
        """Simple summary for document search fallback"""
        if not document_chunks:
            return f"No relevant information found in documents for: '{query}'"
        
        summary = f"Found {len(document_chunks)} relevant sections in documents for '{query}':\n\n"
        for i, chunk in enumerate(document_chunks):
            summary += f"{i+1}. From {chunk.source}: {chunk.content[:150]}...\n\n"
        
        return summary
    
    async def process_uploaded_document(self, file_content: bytes, filename: str) -> List[DocumentChunk]:
        """Process uploaded document"""
        return await self.document_processor.process_document(file_content, filename)
    
    def get_loaded_documents(self) -> List[str]:
        """Get list of loaded document names"""
        return self.document_processor.get_loaded_documents()
    
    def clear_documents(self):
        """Clear all loaded documents"""
        self.document_processor.clear_documents()
    
    async def close(self):
        """Close the HTTP session"""
        if self.session:
            await self.session.close()
            self.session = None
