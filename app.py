import streamlit as st
import config
import os
import sys
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables
load_dotenv()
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
    from core.libgen import LibGenBookDownloader
    from core.source_selector import SourceSelector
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
        "LibGenBookDownloader": LibGenBookDownloader,
        "SourceSelector": SourceSelector,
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
LibGenBookDownloader = st.session_state.modules["LibGenBookDownloader"]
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
    use_agent = st.toggle("🕵️ Deep Research Agent", value=True, help="Enable autonomous planning and multi-step research.")

    if st.button("🗑️ Reset Knowledge Base", type="primary"):
        st.session_state.rag_manager.clear_database()
        st.session_state.messages = [] # Clear chat history
        st.session_state.agent_state = None # Clear agent state
        st.toast("System Reset Complete.", icon="🗑️")
        st.rerun()

# Sidebar
with st.sidebar:
    st.image("https://github.com/streamlit/streamlit/raw/develop/lib/streamlit/static/streamlit-mark-color.png", width=50) 
    st.header(config.APP_NAME)
    
    # Verbose Toggle
    verbose_mode = st.checkbox("Verbose Debug Output", value=False)
    
    # Export Conversation
    if "messages" in st.session_state and st.session_state.messages:
        md_content = f"# {config.APP_NAME} - Research Session\n\n"
        for msg in st.session_state.messages:
            role = msg["role"].capitalize()
            content = msg["content"]
            md_content += f"**{role}**: {content}\n\n---\n\n"
            
        st.download_button(
            "💾 Export Conversation",
            data=md_content,
            file_name="ariel_research_session.md",
            mime="text/markdown"
        )

# Main Interface
st.title(f"{config.APP_NAME} 📚")
st.caption("Local, GPU-Accelerated Research Assistant")

# Tabs for NotebookLM-style UX
tab_chat, tab_sources, tab_diagnostics = st.tabs(["💬 Chat", "📚 Sources", "🛠️ Diagnostics"])

with tab_chat:
    # Display History
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])


# Global Chat Input (Outside Tabs)
if prompt := st.chat_input("Ask a research question..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    # We must write to the Chat Tab specifically
    with tab_chat:
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            message_placeholder = st.empty()

            
            if use_agent:
                # --- AGENT MODE ---
                status_container = st.status("🕵️ **Agent Working...**", expanded=True)
                log_placeholder = status_container.empty()
                log_buffer = []

                # Feedback Callback
                def stream_agent_feedback(message):
                    # Always log to buffer
                    log_buffer.append(message)
                    
                    # Only show in UI if verbose checked OR it looks like a Tool execution
                    if verbose_mode or "Tool:" in message or "Executing" in message:
                        log_text = "\n".join(log_buffer[-5:]) # Show last 5 lines
                        log_placeholder.code(log_text, language="markdown")
                    else:
                        # Simple non-verbose status
                        status_container.update(label="🕵️ **Agent Thinking...**")
                
                # Initialize Agent State if needed
                # Initialize Agent
                if "agent_state" not in st.session_state or st.session_state.agent_state is None:
                    try:
                        from core.agent import ResearchAgent
                        st.session_state.agent_state = ResearchAgent.get_initial_state()
                    except:
                        pass

                try:
                    from core.agent import ResearchAgent
                    
                    agent = ResearchAgent(
                        st.session_state.llm_manager, 
                        st.session_state.rag_manager, 
                        SciHubDownloader(),
                        LibGenBookDownloader(),
                        st.session_state.modules["SourceSelector"](st.session_state.llm_manager),
                        callback=stream_agent_feedback
                    )
                    
                    # Streaming loop
                    for event in agent.run(prompt, previous_state=st.session_state.agent_state):
                        node_name = list(event.keys())[0]
                        state_update = event[node_name]
                        st.session_state.agent_state.update(state_update)
                        
                        if node_name == "chatbot":
                            next_step = state_update.get("next_step")
                            msgs = state_update.get("messages", [])
                            if msgs:
                                last_msg = msgs[-1]
                                if next_step == "tool_call":
                                    status_container.write(f"🤖 **Tool:** `{last_msg['content'].splitlines()[0]}`")
                                else:
                                    st.markdown(last_msg['content'])
                                    st.session_state.messages.append(last_msg)
                                    status_container.update(label="✅ **Done**", state="complete", expanded=False)
                                    st.rerun() # Force UI refresh for Bibliography

                        elif node_name == "tools":
                            out = state_update.get("last_tool_output", "Done")
                            status_container.write(f"⚙️ **Result:** {out[:100]}...")
                                
                except Exception as e:
                    if status_container:
                        status_container.update(label="❌ **Agent Error**", state="error")
                    else:
                        st.error("❌ **Agent Initialization Error**")
                    
                    st.error(f"Agent Logic failed: {e}")
                        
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

with tab_sources:
    st.subheader("📚 Active Bibliography")
    if "agent_state" in st.session_state and st.session_state.agent_state:
        sources_list = st.session_state.agent_state.get('bibliography', [])
        if sources_list:
            import pandas as pd
            df = pd.DataFrame([{
                "Selected": s.get('selected', True),
                "Title": s.get('title'),
                "Author": s.get('author'),
                "Year": s.get('year'),
                "Link": s.get('url') or s.get('scholar_link'),
                "_id": s.get('id')
            } for s in sources_list])
            
            edited = st.data_editor(df, column_config={
                "Link": st.column_config.LinkColumn("Link"),
                "Selected": st.column_config.CheckboxColumn("Selected", default=True)
            }, hide_index=True, key="bib_editor", disabled=["Title", "Author", "Year", "Link"])
            
            if edited is not None:
                # Sync back
                bib = st.session_state.agent_state['bibliography']
                id_map = {b['id']: b for b in bib}
                for i, row in edited.iterrows():
                    if row['_id'] in id_map:
                        id_map[row['_id']]['selected'] = row['Selected']
        else:
            st.info("No sources found yet.")
    else:
        st.info("Agent state not initialized.")

with tab_diagnostics:
    st.subheader("🛠️ System Diagnostics")
    if st.button("Run Tests"):
        from core.capability_tests import CapabilityTester
        res = CapabilityTester(st.session_state.llm_manager).run_all_tests()
        for k,v in res.items():
            if v['status'] == 'PASS': st.success(f"{k}: {v['msg']}")
            else: st.error(f"{k}: {v['msg']}")

    st.subheader("📜 Operational Constitution")
    st.info("Ariel is bound by the following protocols:")
    try:
        with open("ariel_constitution.md", "r", encoding="utf-8") as f:
            const_text = f.read()
            st.markdown(const_text) # Render MD directly
    except Exception as e:
        st.error(f"Could not load Constitution: {e}")

    st.subheader("🧪 Tool Verification Suite")
    if st.button("Run Verbose Tool Test"):
        st.info("Running standalone tool verification script...")
        import subprocess
        try:
            # Run debug_tools.py
            result = subprocess.run([sys.executable, "debug_tools.py"], capture_output=True, text=True)
            st.code(result.stdout, language="text")
            if result.stderr:
                st.error("Errors:")
                st.code(result.stderr)
        except Exception as e:
            st.error(f"Failed to run test: {e}")
