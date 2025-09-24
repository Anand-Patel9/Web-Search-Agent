import streamlit as st
import re
from typing import Optional
from search_agent import SearchAgent
from schemas import SearchResponse

# Initialize session state
def init_session_state():
    if 'search_history' not in st.session_state:
        st.session_state.search_history = []
    if 'search_cache' not in st.session_state:
        st.session_state.search_cache = {}
    if 'current_query' not in st.session_state:
        st.session_state.current_query = ""

# Setup page config
st.set_page_config(
    page_title="Web Search Agent",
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
    /* Style search input */
    div[data-baseweb="input"] input {
        padding-right: 2.5rem !important;
    }
    .search-button {
        position: relative;
        top: -45px;
        right: -95%;
        cursor: pointer;
        font-size: 1.2rem;
        background: none;
        border: none;
    }
</style>
""", unsafe_allow_html=True)

def perform_search_sync(query: str) -> Optional[SearchResponse]:
    import asyncio
    return asyncio.run(perform_search(query))

async def perform_search(query: str) -> Optional[SearchResponse]:
    agent = None
    try:
        agent = SearchAgent()
        return await agent.search(query)
    except Exception as e:
        st.error(f"Search error: {str(e)}")
        return SearchResponse(query=query, results=[], summary=f"Error: {str(e)}")
    finally:
        if agent:
            try:
                await agent.close()
            except Exception as e:
                st.error(f"Error closing agent: {str(e)}")

def validate_query(query: str) -> bool:
    if not query or not query.strip():
        st.error("Please enter a search query")
        return False
    if len(query.strip()) < 2:
        st.error("Query must be at least 2 characters long")
        return False
    return True

def render_sidebar():
    """Render History instead of About"""
    with st.sidebar:
        st.title("History")
        if st.session_state.search_history:
            for i, search in enumerate(reversed(st.session_state.search_history)):
                if st.button(f"🔍 {search}", key=f"history_{i}", use_container_width=True):
                    st.session_state.current_query = search
                    st.rerun()
        else:
            st.info("No search history yet.")

def render_search_results(response: SearchResponse):
    if not response.results:
        st.warning("No results found.")
        return
    
    st.success(f"Found {len(response.results)} results for '{response.query}'")
    st.subheader("AI Summary:")
    st.info(response.summary)
    
    st.subheader("Search Results:")
    for i, result in enumerate(response.results):
        with st.expander(f"{i+1}. {result.title}", expanded=i < 2):
            st.markdown(f"**Title:** {result.title}")
            st.markdown(f"**URL:** [{result.url}]({result.url})")
            st.markdown(f"**Snippet:** {result.snippet}")
            if hasattr(result, 'relevance_score'):
                st.metric("Relevance", f"{result.relevance_score:.2f}")

def main():
    init_session_state()
    
    st.markdown('<h1 class="main-header">🔍 Web Search Agent</h1>', unsafe_allow_html=True)
    
    # Search bar with ENTER trigger
    query = st.text_input(
        "Enter your search query",
        placeholder="Search for anything...",
        key="search_input",
        value=st.session_state.current_query,
        on_change=lambda: st.session_state.update({"trigger_search": True})
    )
    
    # Small search icon button (clickable)
    if query.strip():
        search_icon = st.button("🔍", key="search_icon", help="Search", use_container_width=False)
    else:
        search_icon = False
    
    render_sidebar()
    
    # Trigger search if Enter pressed OR search icon clicked
    if (st.session_state.get("trigger_search") or search_icon) and query:
        st.session_state.trigger_search = False
        if validate_query(query):
            with st.spinner("Searching the web and generating AI summary..."):
                try:
                    if query in st.session_state.search_cache:
                        response = st.session_state.search_cache[query]
                        st.info("📦 Loaded from cache")
                    else:
                        response = perform_search_sync(query)
                        st.session_state.search_cache[query] = response
                    
                    if query not in st.session_state.search_history:
                        st.session_state.search_history.append(query)
                    
                    st.session_state.current_query = query
                    render_search_results(response)
                except Exception as e:
                    st.error(f"Unexpected error: {str(e)}")

if __name__ == "__main__":
    main()