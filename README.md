# 🔍 Web Search Agent

An intelligent **AI-powered web search assistant** built with **Streamlit**, integrating real-time web search (via **Serper API**) and AI-driven summarization (via **Groq models**).  
The agent delivers concise, context-aware summaries of search results — allowing users to grasp key insights without opening multiple tabs.

---

## 🚀 Features

✅ **Real-Time Web Search** — Fetches live search results using the Serper (Google Search) API.  
🧠 **AI-Powered Summarization** — Generates clear and comprehensive summaries using Groq LLMs (LLaMA 3.1, Gemma2, Mixtral).  
💾 **Smart Caching** — Stores previously searched queries and results to reduce redundant API calls.  
🕒 **Search History Sidebar** — Quickly revisit past queries with a single click.  
🎨 **Interactive & Modern UI** — Built using Streamlit with clean design and responsive styling.  
⚡ **Automatic Model Fallbacks** — Switches between multiple Groq models if one fails or times out.  
🧩 **Error Resilience** — Gracefully handles missing API keys, network errors, and timeouts.

---

## 🧩 Project Structure
Web-Search-Agent/
├── app.py # Main Streamlit frontend and search workflow
├── search_agent.py # Core agent logic (Serper search + Groq AI summary)
├── schemas.py # Pydantic data schemas for structured responses
├── requirements.txt # List of dependencies
└── README.md # Project documentation
