# document_processor.py
import aiohttp
import asyncio
from typing import List, Optional, Dict, Any
import io
import streamlit as st
# Import from models instead of schemas
from models import DocumentChunk
from search_agent import SearchAgent

class DocumentProcessor:
    def __init__(self):
        self.loaded_documents: Dict[str, List[DocumentChunk]] = {}
    
    async def process_document(self, file_content: bytes, filename: str) -> List[DocumentChunk]:
        """Process uploaded document and chunk it"""
        try:
            if filename.endswith('.docx'):
                chunks = await self._process_docx(file_content, filename)
            elif filename.endswith('.pdf'):
                chunks = await self._process_pdf(file_content, filename)  # This method was missing
            elif filename.endswith('.txt'):
                chunks = await self._process_txt(file_content, filename)
            else:
                raise ValueError(f"Unsupported file type: {filename}")
            
            self.loaded_documents[filename] = chunks
            return chunks
            
        except Exception as e:
            raise Exception(f"Document processing failed: {str(e)}")
    
    async def _process_docx(self, file_content: bytes, filename: str) -> List[DocumentChunk]:
        """Process DOCX file"""
        try:
            from docx import Document
            document = Document(io.BytesIO(file_content))
            chunks = []
            
            full_text = []
            for para in document.paragraphs:
                if para.text.strip():
                    full_text.append(para.text)
            
            # Simple chunking
            text = "\n".join(full_text)
            return self._split_text_into_chunks(text, filename)
            
        except ImportError:
            raise Exception("python-docx package required for DOCX processing. Install with: pip install python-docx")
        except Exception as e:
            raise Exception(f"DOCX processing error: {str(e)}")
    
    async def _process_pdf(self, file_content: bytes, filename: str) -> List[DocumentChunk]:
        """Process PDF file - THIS METHOD WAS MISSING"""
        try:
            import PyPDF2
            pdf_file = io.BytesIO(file_content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            chunks = []
            
            for page_num, page in enumerate(pdf_reader.pages):
                text = page.extract_text()
                if text.strip():
                    # Clean the text
                    text = self._clean_text(text)
                    
                    # Split into paragraphs and create chunks
                    paragraphs = [p for p in text.split('\n\n') if p.strip()]
                    
                    for para in paragraphs:
                        if len(para.strip()) > 50:  # Only include substantial paragraphs
                            chunks.append(DocumentChunk(
                                content=para.strip(),
                                source=filename,
                                page=page_num + 1,
                                metadata={
                                    "page": page_num + 1,
                                    "chunk_size": len(para),
                                    "type": "paragraph"
                                }
                            ))
            
            return chunks
        except ImportError:
            raise Exception("PyPDF2 package required for PDF processing. Install with: pip install PyPDF2")
        except Exception as e:
            # Fallback to simple PDF processing
            return await self._process_pdf_fallback(file_content, filename)
    
    async def _process_pdf_fallback(self, file_content: bytes, filename: str) -> List[DocumentChunk]:
        """Fallback PDF processing"""
        try:
            # Try alternative PDF processing
            import PyPDF2
            pdf_file = io.BytesIO(file_content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            chunks = []
            
            for page_num, page in enumerate(pdf_reader.pages):
                text = page.extract_text()
                if text.strip():
                    chunks.append(DocumentChunk(
                        content=text.strip(),
                        source=filename,
                        page=page_num + 1,
                        metadata={"page": page_num + 1, "chunk_size": len(text)}
                    ))
            
            return chunks
        except Exception as e:
            raise Exception(f"PDF processing failed: {str(e)}")
    
    async def _process_txt(self, file_content: bytes, filename: str) -> List[DocumentChunk]:
        """Process TXT file"""
        try:
            text = file_content.decode('utf-8')
            return self._split_text_into_chunks(text, filename)
        except Exception as e:
            raise Exception(f"TXT processing error: {str(e)}")
    
    def _split_text_into_chunks(self, text: str, filename: str, chunk_size: int = 500) -> List[DocumentChunk]:
        """Split text into chunks of specified size"""
        chunks = []
        
        # Split into sentences first
        sentences = text.replace('. ', '.\n').split('\n')
        
        current_chunk = ""
        for sentence in sentences:
            if len(current_chunk) + len(sentence) < chunk_size:
                current_chunk += sentence + " "
            else:
                if current_chunk.strip():
                    chunks.append(DocumentChunk(
                        content=current_chunk.strip(),
                        source=filename,
                        metadata={"chunk_size": len(current_chunk)}
                    ))
                current_chunk = sentence + " "
        
        # Add the last chunk
        if current_chunk.strip():
            chunks.append(DocumentChunk(
                content=current_chunk.strip(),
                source=filename,
                metadata={"chunk_size": len(current_chunk)}
            ))
        
        return chunks
    
    def _clean_text(self, text: str) -> str:
        """Clean extracted text"""
        # Remove excessive whitespace
        text = ' '.join(text.split())
        # Remove page numbers and headers/footers
        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            line = line.strip()
            # Skip likely page numbers and very short lines (headers/footers)
            if line.isdigit() or len(line) < 5:
                continue
            cleaned_lines.append(line)
        return '\n'.join(cleaned_lines)
    
    async def search_documents(self, query: str, top_k: int = 5) -> List[DocumentChunk]:
        """Enhanced semantic search with better keyword matching"""
        if not self.loaded_documents:
            return []
        
        all_chunks = []
        for doc_chunks in self.loaded_documents.values():
            all_chunks.extend(doc_chunks)
        
        # Enhanced keyword-based relevance scoring
        scored_chunks = []
        query_lower = query.lower()
        query_words = [word for word in query_lower.split() if len(word) > 2]  # Filter short words
        
        for chunk in all_chunks:
            content_lower = chunk.content.lower()
            score = 0
            
            # Score based on word matches
            for word in query_words:
                if word in content_lower:
                    # Higher score for exact matches and multiple occurrences
                    score += content_lower.count(word) * 2
            
            # Bonus for exact phrase match
            if query_lower in content_lower:
                score += 10
            
            # Bonus for title/heading-like content (lines with few words)
            lines = chunk.content.split('\n')
            for line in lines:
                line_lower = line.lower()
                if len(line.split()) <= 10:  # Likely a heading
                    if any(word in line_lower for word in query_words):
                        score += 5
            
            if score > 0:
                scored_chunks.append((score, chunk))
        
        # Sort by score and return top_k
        scored_chunks.sort(key=lambda x: x[0], reverse=True)
        return [chunk for score, chunk in scored_chunks[:top_k]]
    
    def get_loaded_documents(self) -> List[str]:
        """Get list of loaded document names"""
        return list(self.loaded_documents.keys())
    
    def clear_documents(self):
        """Clear all loaded documents"""
        self.loaded_documents.clear()
    
    def test_document_search():
        """Test if document search is working"""
        if st.session_state.loaded_documents:
            st.sidebar.subheader("🧪 Test Document Search")
            test_query = st.sidebar.text_input("Test query", value="test")
            if st.sidebar.button("Test Search"):
                try:
                    agent = SearchAgent()
                    chunks = asyncio.run(agent.document_processor.search_documents(test_query))
                    st.sidebar.write(f"Found {len(chunks)} document chunks")
                    for i, chunk in enumerate(chunks[:3]):
                        st.sidebar.write(f"Chunk {i+1}: {chunk.content[:100]}...")
                        asyncio.run(agent.close())
                except Exception as e:
                    st.sidebar.error(f"Test failed: {e}")