# search_agent.py
import aiohttp
import asyncio
import json
from typing import List, Optional, Dict, Any
import streamlit as st
from schemas import SearchResponse, SearchResult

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
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def search(self, query: str) -> SearchResponse:
        """Perform a web search and generate AI summary"""
        if not self.session:
            self.session = aiohttp.ClientSession()
        
        try:
            # First, perform web search
            search_results = await self._perform_web_search(query)
            
            # Then, generate AI summary using Groq
            summary = await self._generate_summary(query, search_results)
            
            return SearchResponse(
                query=query,
                results=search_results,
                summary=summary
            )
            
        except Exception as e:
            raise Exception(f"Search failed: {str(e)}")
    
    async def _perform_web_search(self, query: str) -> List[SearchResult]:
        """Perform web search using Serper API"""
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
        
        # Correct Serper API endpoint
        async with self.session.post(
            "https://google.serper.dev/search",  # Corrected endpoint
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
        """Parse Serper API response into SearchResult objects"""
        results = []
        
        # Parse organic results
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
        """Calculate relevance score based on search position"""
        if position <= 3:
            return 0.9
        elif position <= 6:
            return 0.7
        elif position <= 10:
            return 0.5
        else:
            return 0.3
    
    async def _generate_summary(self, query: str, results: List[SearchResult]) -> str:
        """Generate AI summary using Groq API - tries multiple models"""
        if not self.groq_api_key:
            # Fallback to simple summary if Groq is not configured
            return self._generate_simple_summary(query, results)
        
        # Prepare context from search results
        context = "\n".join([f"{i+1}. {r.title}: {r.snippet}" for i, r in enumerate(results[:3])])
        
        prompt = f"""
        Based on the following search results for "{query}", provide a comprehensive summary:
        
        {context}
        
        Please provide a concise yet informative summary that:
        1. Captures the main points from the top results
        2. Highlights any consensus or conflicting information
        3. Is written in clear, natural language
        4. Is approximately 2-3 paragraphs long
        
        Summary:
        """
        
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
                            "content": "You are a helpful assistant that summarizes web search results clearly and concisely."
                        },
                        {
                            "role": "user",
                            "content": prompt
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
                        print(f"✅ Successfully used model: {model}")
                        return data["choices"][0]["message"]["content"].strip()
                    else:
                        error_text = await response.text()
                        print(f"❌ Model {model} failed: {error_text}")
                        continue  # Try next model
                        
            except asyncio.TimeoutError:
                print(f"⏰ Model {model} timeout, trying next...")
                continue
            except Exception as e:
                print(f"❌ Model {model} exception: {str(e)}")
                continue
        
        # If all models fail, fall back to simple summary
        print("⚠️ All Groq models failed, using simple summary")
        return self._generate_simple_summary(query, results)
    
    def _generate_simple_summary(self, query: str, results: List[SearchResult]) -> str:
        """Generate a simple summary when AI is not available"""
        if not results:
            return f"No results found for '{query}'. Try broadening your search terms or checking for typos."
        
        top_results = results[:3]
        summary = f"Found {len(results)} results for '{query}'. "
        
        if top_results:
            summary += "Top results include:\n\n"
            for i, result in enumerate(top_results):
                summary += f"{i+1}. {result.title}: {result.snippet[:150]}...\n\n"
        
        return summary
    
    async def close(self):
        """Close the HTTP session"""
        if self.session:
            await self.session.close()
            self.session = None