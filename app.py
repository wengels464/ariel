import streamlit as st
import config
import os
from pathlib import Path
from core.ingest import get_loader
from core.rag import RAGManager
from core.llm import LLMManager
from core.scihub import SciHubDownloader
import shutil
from core.process_guard import enforce_singleton

# 0. Enforce Singleton (Kill Zombies)
enforce_singleton()

# Page Init
st.set_page_config(
    page_title=config.APP_NAME,
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize Session State
if "rag_manager" not in st.session_state or "llm_manager" not in st.session_state:
    with st.status("🚀 Booting up Ariel...", expanded=True) as status:
        
        # 1. RAG
        if "rag_manager" not in st.session_state or not hasattr(st.session_state.rag_manager, 'clear_database'):
            status.write("🧠 Connecting to Knowledge Base (ChromaDB)...")
            st.session_state.rag_manager = RAGManager()
            status.write("✅ Knowledge Base Connected.")

        # 2. LLM
        if "llm_manager" not in st.session_state:
            status.write(f"🏎️ Warming up GPU (Layers: {config.N_GPU_LAYERS})...")
            status.write(f"📝 Loading Model: {config.DEFAULT_MODEL_FILENAME}...")
            try:
                st.session_state.llm_manager = LLMManager()
                status.write("✅ Model Loaded into VRAM.")
            except Exception as e:
                status.update(label="❌ Initialization Failed", state="error")
                st.error(f"Failed to initialize LLM: {e}")
                st.session_state.llm_manager = None
                st.stop()
        
        status.update(label="Ariel is Ready!", state="complete", expanded=False)

if "messages" not in st.session_state:
    st.session_state.messages = []

# Sidebar
with st.sidebar:
    st.header("🧠 Knowledge Base")
    
    # Paper Ingestion
    uploaded_files = st.file_uploader(
        "Upload Documents (PDF, EPUB, HTML)", 
        type=["pdf", "epub", "html"], 
        accept_multiple_files=True
    )
    
    if uploaded_files:
        if st.button("Process Uploads"):
            with st.status("Ingesting documents...") as status:
                for uploaded_file in uploaded_files:
                    # Save temporary file
                    temp_path = config.DATA_DIR / uploaded_file.name
                    with open(temp_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    
                    status.write(f"Parsing {uploaded_file.name}...")
                    loader = get_loader(str(temp_path))
                    documents = loader.load()
                    
                    status.write(f"Embedding {len(documents)} chunks...")
                    st.session_state.rag_manager.add_documents(documents)
                    
                    # Optional: Move to permanent storage or keep in data dir
                status.update(label="Ingestion Complete!", state="complete", expanded=False)
            st.success(f"Processed {len(uploaded_files)} files.")

    st.divider()
    
    # Sci-Hub Tool
    st.subheader("🌐 Sci-Hub Retrieve")
    doi_input = st.text_input("DOI or URL")
    if st.button("Fetch Paper") and doi_input:
        downloader = SciHubDownloader()
        with st.spinner("Fetching from Sci-Hub..."):
            path = downloader.fetch(doi_input)
            if path:
                st.success(f"Downloaded: {os.path.basename(path)}")
                # Auto-ingest?
                if st.checkbox("Auto-ingest after download?", value=True):
                    loader = get_loader(path)
                    docs = loader.load()
                    st.session_state.rag_manager.add_documents(docs)
                    st.info("Ingested into Brain.")
            else:
                st.error("Failed to download paper.")

    st.divider()
    
    st.header("⚙️ Settings")
    
    # Model Status
    if os.path.exists(config.MODEL_PATH):
        st.success(f"Model Found: {config.DEFAULT_MODEL_FILENAME}")
    else:
        st.error(f"Model Missing: {config.DEFAULT_MODEL_FILENAME}")
        st.info(f"Please download a GGUF model to: {config.MODELS_DIR}")

    # RAG Settings
    n_results = st.slider("Retrieval Depth (Chunks)", 1, 50, 15, help="Number of document chunks to retrieve for context.")
    relevance_threshold = st.slider("Relevance Cutoff (Distance)", 0.0, 2.0, 1.2, 0.1, help="Lower is stricter. Documents with distance > threshold are ignored.")

    if st.button("🗑️ Reset Knowledge Base", type="primary"):
        st.session_state.rag_manager.clear_database()
        st.session_state.messages = [] # Clear chat history
        st.toast("Knowledge base has been fully reset. Chat history cleared.", icon="🗑️")
        st.rerun()

# Main Chat Interface
st.title(f"{config.APP_NAME} 📚")
st.caption("Local, GPU-Accelerated Research Assistant")

# Display History
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Chat Input
if prompt := st.chat_input("Ask a research question..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        
        # 1. Retrieve Context
        message_placeholder.markdown("🔍 *Searching knowledge base...*")
        results = st.session_state.rag_manager.query(prompt, n_results=n_results, distance_threshold=relevance_threshold)
        
        context_text = ""
        sources = set()
        
        # Debug / Transparency View
        with st.expander("🔍 Inspect Retrieved Context (Transparency)", expanded=False):
            if results['documents'] and results['documents'][0]:
                for i, doc in enumerate(results['documents'][0]):
                    meta = results['metadatas'][0][i]
                    dist = results['distances'][0][i]
                    source_name = meta.get('source', 'Unknown')
                    
                    st.markdown(f"**Chunk {i+1}** (Source: `{source_name}`, Distance: `{dist:.4f}`)")
                    st.caption(doc[:300] + "...")
                    st.divider()
                    
                    sources.add(source_name)
                    context_text += f"[Source: {source_name}]\n{doc}\n\n"
            else:
                st.warning("No documents passed the relevance filter.")
        
        if not context_text:
            context_text = "NO CONTEXT FOUND. DATABASE IS EMPTY OR IRRELEVANT."
        
        if not context_text:
            context_text = "NO CONTEXT FOUND. DATABASE IS EMPTY OR IRRELEVANT."
            message_placeholder.warning("⚠️ No relevant documents found in knowledge base. Answering from internal model knowledge.")
            sources = set()

        # 2. Construct Prompt
        system_prompt = f"""You are Ariel, an advanced research assistant.
Use the following context to answer the user's question with academic depth.
Citations are crucial. Always reference the source names provided in the context.
If the context is empty, you MUST state: "I could not find this in your documents, but based on general knowledge..."

Context:
{context_text}
"""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ]

        # 3. Generate
        message_placeholder.markdown("🧠 *Thinking...*")
        if st.session_state.llm_manager and st.session_state.llm_manager.llm:
            # Stream the response
            full_response = ""
            try:
                message_placeholder.markdown("🧠 *Thinking...*")
                # Add source context to the prompt but don't show it in the final output yet
                stream = st.session_state.llm_manager.complete(messages, stream=True)
                
                for chunk in stream:
                    delta = chunk['choices'][0]['delta'].get('content', '')
                    full_response += delta
                    # Update screen with accumulator
                    message_placeholder.markdown(full_response + "▌")
                
                # Append Sources
                if sources:
                    full_response += "\n\n**Sources:**\n" + "\n".join([f"- {s}" for s in sources])
                
                message_placeholder.markdown(full_response)
                st.session_state.messages.append({"role": "assistant", "content": full_response})
            except Exception as e:
                st.error(f"Generation Error: {e}")
        else:
            st.error("LLM not initialized. Check model path.")

