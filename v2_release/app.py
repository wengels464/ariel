import streamlit as st
import config
import os
from pathlib import Path
# Page Init (Must be first)
st.set_page_config(
    page_title=config.APP_NAME,
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

@st.cache_resource(show_spinner=False)
def load_core_modules():
    """
    Lazy load heavy modules (Torch, ChromaDB, LlamaCpp) to prevent UI blocking.
    Returns a dict of classes to be used.
    """
    import importlib
    
    # We update a progress placeholder if passed, but st.cache_resource makes that tricky.
    # Instead, we just do the imports here.
    
    from core.rag import RAGManager
    from core.llm import LLMManager
    from core.scihub import SciHubDownloader
    from core.ingest import get_loader
    from core.process_guard import enforce_singleton
    try:
        from core.agent import ResearchAgent
    except ImportError:
        ResearchAgent = None

    return {
        "RAGManager": RAGManager,
        "LLMManager": LLMManager,
        "SciHubDownloader": SciHubDownloader,
        "get_loader": get_loader,
        "enforce_singleton": enforce_singleton,
        "ResearchAgent": ResearchAgent
    }

# 1. Show Splash Screen
if "modules" not in st.session_state:
    placeholder = st.empty()
    with placeholder.status("🚀 Booting up Ariel...", expanded=True) as status:
        status.write("📦 Importing Heavy Libraries (Torch, CUDA)...")
        modules = load_core_modules()
        st.session_state.modules = modules
        
        # 0. Enforce Singleton (Now that we have the function)
        modules["enforce_singleton"]()
        
        status.write("🧠 Connecting to Knowledge Base (ChromaDB)...")
        if "rag_manager" not in st.session_state or not hasattr(st.session_state.rag_manager, 'clear_database'):
             st.session_state.rag_manager = modules["RAGManager"]()
        status.write("✅ Knowledge Base Connected.")

        status.write(f"🏎️ Warming up GPU (Layers: {config.N_GPU_LAYERS})...")
        if "llm_manager" not in st.session_state:
            try:
                st.session_state.llm_manager = modules["LLMManager"]()
                status.write("✅ Model Loaded into VRAM.")
            except Exception as e:
                status.update(label="❌ Initialization Failed", state="error")
                st.error(f"Failed to initialize LLM: {e}")
                st.session_state.llm_manager = None
                st.stop()
        
        status.update(label="Ariel is Ready!", state="complete", expanded=False)
    # Clear the splash screen after first load if desired, or keep it closed
    # placeholder.empty() # Uncomment to remove it completely

# Unpack for easy access in the rest of the script (Aliasing)
RAGManager = st.session_state.modules["RAGManager"]
LLMManager = st.session_state.modules["LLMManager"]
SciHubDownloader = st.session_state.modules["SciHubDownloader"]
get_loader = st.session_state.modules["get_loader"]
ResearchAgent = st.session_state.modules["ResearchAgent"]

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

    st.divider()
    use_agent = st.toggle("🕵️ Deep Research Agent", value=False, help="Enable autonomous planning and multi-step research.")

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
        
        if use_agent:
            # --- AGENT MODE ---
            try:
                from core.agent import ResearchAgent
                # Check for downloader existance
                sci_downloader = SciHubDownloader() # Initialize here safely if not in state
                
                # Initialize Agent
                agent = ResearchAgent(
                    st.session_state.llm_manager, 
                    st.session_state.rag_manager, 
                    sci_downloader
                )
                
                status_container = st.status("🕵️ **Agent Working...**", expanded=True)
                final_report = ""
                
                # Streaming loop
                for event in agent.run(prompt):
                    # event is a dict like {'planner': {'sub_questions': [...]}}
                    node_name = list(event.keys())[0]
                    state_update = event[node_name]
                    
                    if node_name == "planner":
                        questions = state_update.get('sub_questions', [])
                        status_container.write("📝 **Plan Created:**")
                        for q in questions:
                            status_container.markdown(f"- {q}")
                            
                    elif node_name == "researcher":
                        current_q = state_update.get('current_question')
                        if current_q:
                            status_container.write(f"🔎 **Researching:** {current_q}")
                            # findings = state_update.get('findings', [])
                            # if findings:
                            #    status_container.caption(findings[-1][:100] + "...")
                            
                    elif node_name == "writer":
                        status_container.update(label="✅ **Research Complete!**", state="complete", expanded=False)
                        final_report = state_update.get('report', "Error generating report.")
            
                message_placeholder.markdown(final_report)
                st.session_state.messages.append({"role": "assistant", "content": final_report})

            except Exception as e:
                status_container.update(label="❌ **Agent Error**", state="error")
                st.error(f"Agent Logic failed: {e}")
                import traceback
                st.error(traceback.format_exc())

        else:
            # --- STANDARD RAG MODE ---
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
                message_placeholder.warning("⚠️ No relevant documents found. Answering from internal model knowledge.")
            
            # 2. Construct Prompt
            system_prompt = f"""You are Ariel, an advanced research assistant.
            Use the following context to answer the user's question with academic depth.
            Citations are crucial. Always reference the source names provided in the context.
            If the context is empty, you MUST state: "I could not find this in your documents, but based on general knowledge..."
            
            Context:
            {context_text}
            """
            
            messages_llm = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ]

            # 3. Generate
            try:
                message_placeholder.markdown("🧠 *Thinking...*")
                if st.session_state.llm_manager and st.session_state.llm_manager.llm:
                    stream = st.session_state.llm_manager.complete(messages_llm, stream=True)
                    
                    full_response = ""
                    for chunk in stream:
                        delta = chunk['choices'][0]['delta'].get('content', '')
                        full_response += delta
                        message_placeholder.markdown(full_response + "▌")
                    
                    # Append Sources (Standard Mode)
                    if sources:
                        full_response += "\n\n**Sources:**\n" + "\n".join([f"- {s}" for s in sources])
                    
                    message_placeholder.markdown(full_response)
                    st.session_state.messages.append({"role": "assistant", "content": full_response})
                else:
                    st.error("LLM not initialized.")
            except Exception as e:
                st.error(f"Generation Error: {e}")

