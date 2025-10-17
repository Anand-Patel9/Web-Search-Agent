import asyncio
import streamlit as st
import re
from typing import Optional
from search_agent import SearchAgent
from models import SearchResponse, SearchSource

# Initialize session state
def init_session_state():
    if 'search_history' not in st.session_state:
        st.session_state.search_history = []
    if 'search_cache' not in st.session_state:
        st.session_state.search_cache = {}
    if 'current_query' not in st.session_state:
        st.session_state.current_query = ""
    if 'loaded_documents' not in st.session_state:
        st.session_state.loaded_documents = []
    if 'active_tab' not in st.session_state:
        st.session_state.active_tab = "Web Search Agent"
    if 'document_processor' not in st.session_state:
        from document_processor import DocumentProcessor
        st.session_state.document_processor = DocumentProcessor()

# Setup page config
st.set_page_config(
    page_title="AI Search Agent",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Add custom styling
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1E88E5;
        text-align: center;
        margin-bottom: 1rem;
    }
    .result-card {
        padding: 15px;
        border-radius: 10px;
        border-left: 5px solid #1E88E5;
        background-color: #f0f2f6;
        margin-bottom: 15px;
    }
    .error-box {
        background-color: #ffebee;
        padding: 15px;
        border-radius: 10px;
        border-left: 5px solid #f44336;
        margin: 15px 0;
    }
    .document-box {
        background-color: #e8f5e8;
        padding: 15px;
        border-radius: 10px;
        border-left: 5px solid #4caf50;
        margin: 10px 0;
    }
    /* Style the tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 2px;
    }
    .stTabs [data-baseweb="tab"] {
        height: 50px;
        white-space: pre-wrap;
        background-color: #f0f2f6;
        border-radius: 4px 4px 0px 0px;
        gap: 1px;
        padding-top: 10px;
        padding-bottom: 10px;
    }
    .stTabs [aria-selected="true"] {
        background-color: #1E88E5;
        color: white;
    }
</style>
""", unsafe_allow_html=True)

async def perform_search(query: str, use_documents: bool = False) -> Optional[SearchResponse]:
    agent = None
    try:
        agent = SearchAgent()
        return await agent.search(query, use_documents)
    except Exception as e:
        st.error(f"Search error: {str(e)}")
        return SearchResponse(query=query, results=[], summary=f"Error: {str(e)}")
    finally:
        if agent:
            try:
                await agent.close()
            except Exception as e:
                st.error(f"Error closing agent: {str(e)}")

def perform_search_sync(query: str, use_documents: bool = False) -> Optional[SearchResponse]:
    return asyncio.run(perform_search(query, use_documents))

def validate_query(query: str) -> bool:
    if not query or not query.strip():
        st.error("Please enter a search query")
        return False
    if len(query.strip()) < 2:
        st.error("Query must be at least 2 characters long")
        return False
    return True

def render_sidebar():
    """Enhanced sidebar with document management"""
    with st.sidebar:
        st.title("📚 Documents & History")
        
        # Document upload section - Show for both tabs but emphasize for RAG
        st.subheader("Upload Documents")
        uploaded_file = st.file_uploader(
            "Choose files", 
            type=['docx', 'pdf', 'txt'],
            accept_multiple_files=False,
            key="file_uploader",
            help="Upload documents to use with RAG Agent"
        )
        
        if uploaded_file is not None:
            if st.button("Process Document", type="primary"):
                with st.spinner(f"Processing {uploaded_file.name}..."):
                    try:
                        # Process the uploaded file
                        agent = SearchAgent()
                        chunks = asyncio.run(agent.process_uploaded_document(
                            uploaded_file.getvalue(), 
                            uploaded_file.name
                        ))
                        
                        if uploaded_file.name not in st.session_state.loaded_documents:
                            st.session_state.loaded_documents.append(uploaded_file.name)
                        
                        st.success(f"✅ Processed {uploaded_file.name} ({len(chunks)} chunks)")
                        
                        # Show first chunk preview
                        if chunks:
                            with st.expander("First chunk preview"):
                                st.write(chunks[0].content[:200] + "..." if len(chunks[0].content) > 200 else chunks[0].content)
                        
                        asyncio.run(agent.close())
                        
                    except Exception as e:
                        st.error(f"Failed to process document: {str(e)}")
        
        # Show loaded documents
        if st.session_state.loaded_documents:
            st.subheader("📂 Loaded Documents")
            for doc in st.session_state.loaded_documents:
                st.write(f"📄 {doc}")
            
            if st.button("Clear All Documents", type="secondary"):
                st.session_state.loaded_documents = []
                st.rerun()
        else:
            st.info("ℹ️ No documents loaded. Upload documents to use RAG Agent.")
        
        # Search history (common for both tabs)
        st.subheader("📖 Search History")
        if st.session_state.search_history:
            # Show only the last 10 searches
            recent_searches = st.session_state.search_history[-10:]
            for i, search in enumerate(reversed(recent_searches)):
                if st.button(f"🔍 {search}", key=f"history_{i}", use_container_width=True):
                    st.session_state.current_query = search
                    st.rerun()
        else:
            st.info("No search history yet.")

def render_search_results(response: SearchResponse):
    """Enhanced results rendering with document support"""
    
    # Show search source
    source_badge = "📄 Documents" if response.source == SearchSource.DOCUMENT else "🌐 Web"
    st.success(f"{source_badge} | Found {len(response.results)} results for '{response.query}'")
    
    # AI Summary
    st.subheader("🤖 AI Summary:")
    if response.source == SearchSource.DOCUMENT:
        st.info(response.summary)
    else:
        st.info(response.summary)
    
    # Results
    st.subheader("🔍 Search Results:")
    for i, result in enumerate(response.results):
        with st.expander(f"{i+1}. {result.title}", expanded=i < 2):
            st.markdown(f"**Title:** {result.title}")
            if result.source == "document":
                st.markdown(f"**Source:** 📄 {result.url.replace('#', '')}")
                if result.metadata.get('page'):
                    st.markdown(f"**Page:** {result.metadata['page']}")
            else:
                st.markdown(f"**URL:** [{result.url}]({result.url})")
            st.markdown(f"**Snippet:** {result.snippet}")
            if hasattr(result, 'relevance_score'):
                st.metric("Relevance", f"{result.relevance_score:.2f}")

def web_search_tab():
    """Web Search Agent Tab"""
    st.header("🌐 Web Search Agent")
    st.markdown("Search the web and get AI-powered summaries of the results.")
    
    col1, col2 = st.columns([4, 1])
    
    with col1:
        query = st.text_input(
            "Enter your search query",
            placeholder="What would you like to search on the web?",
            key="web_search_input",
            value=st.session_state.current_query,
        )
    
    with col2:
        st.write("")  # Spacer
        st.write("")  # Spacer
        search_clicked = st.button("🔍 Search Web", use_container_width=True, type="primary")
    
    if search_clicked and query:
        if validate_query(query):
            with st.spinner("🌐 Searching the web and generating AI summary..."):
                try:
                    cache_key = f"web_{query}"
                    
                    if cache_key in st.session_state.search_cache:
                        response = st.session_state.search_cache[cache_key]
                        st.info("📦 Loaded from cache")
                    else:
                        response = perform_search_sync(query, use_documents=False)
                        st.session_state.search_cache[cache_key] = response
                    
                    if query not in st.session_state.search_history:
                        st.session_state.search_history.append(query)
                    
                    st.session_state.current_query = query
                    render_search_results(response)
                    
                except Exception as e:
                    st.error(f"Search error: {str(e)}")

def rag_agent_tab():
    """RAG Agent Tab"""
    st.header("📄 RAG Agent")
    
    # Document status at the top of RAG tab
    if not st.session_state.loaded_documents:
        st.warning("""
        ⚠️ **No documents loaded!** 
        
        To use RAG Agent:
        1. Go to the sidebar on the left
        2. Click on 'Browse files' under 'Upload Documents'
        3. Select your document (PDF, DOCX, or TXT)
        4. Click 'Process Document'
        5. Come back here and ask questions about your document!
        """)
    else:
        st.success(f"✅ **{len(st.session_state.loaded_documents)} document(s) loaded and ready for search!**")
    
    st.markdown("Ask questions about your uploaded documents and get AI-powered answers.")
    
    col1, col2 = st.columns([4, 1])
    
    with col1:
        query = st.text_input(
            "Ask about your documents",
            placeholder="What would you like to know from your documents?",
            key="rag_search_input",
            value=st.session_state.current_query,
            disabled=not st.session_state.loaded_documents
        )
    
    with col2:
        st.write("")  # Spacer
        st.write("")  # Spacer
        search_clicked = st.button("🔍 Search Documents", 
                                 use_container_width=True, 
                                 type="primary",
                                 disabled=not st.session_state.loaded_documents)
    
    if search_clicked and query:
        if not st.session_state.loaded_documents:
            st.error("Please upload documents first in the sidebar")
            return
            
        if validate_query(query):
            # DEBUG: Show what's being passed to search
            st.sidebar.subheader("🔍 Debug RAG Search")
            st.sidebar.write(f"Query: {query}")
            st.sidebar.write(f"Documents loaded: {len(st.session_state.loaded_documents)}")
            st.sidebar.write(f"Use documents flag: True")
            
            with st.spinner("📄 Searching documents and generating AI summary..."):
                try:
                    cache_key = f"rag_{query}"
                    
                    if cache_key in st.session_state.search_cache:
                        response = st.session_state.search_cache[cache_key]
                        st.info("📦 Loaded from cache")
                    else:
                        # DEBUG: Show that we're calling perform_search_sync with use_documents=True
                        st.sidebar.write("🔄 Calling perform_search_sync with use_documents=True")
                        response = perform_search_sync(query, use_documents=True)
                        st.session_state.search_cache[cache_key] = response
                    
                    # DEBUG: Show the response source
                    st.sidebar.write(f"Response source: {response.source}")
                    
                    if query not in st.session_state.search_history:
                        st.session_state.search_history.append(query)
                    
                    st.session_state.current_query = query
                    render_search_results(response)
                    
                except Exception as e:
                    st.error(f"RAG search error: {str(e)}")
    
    # Show loaded documents in the main RAG tab as well for visibility
    if st.session_state.loaded_documents:
        with st.expander("📂 Currently Loaded Documents"):
            for doc in st.session_state.loaded_documents:
                st.write(f"📄 {doc}")

def main():
    init_session_state()
    
    st.markdown('<h1 class="main-header">🤖 AI Search Agent</h1>', unsafe_allow_html=True)
    
    # Render sidebar FIRST - this is important!
    render_sidebar()
    
    # Create tabs
    tab1, tab2 = st.tabs(["🌐 Web Search Agent", "📄 RAG Agent"])
    
    with tab1:
        web_search_tab()
    
    with tab2:
        rag_agent_tab()

if __name__ == "__main__":
    main()