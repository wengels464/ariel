import streamlit as st
import config

st.set_page_config(
    page_title=config.APP_NAME,
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title(f"{config.APP_NAME} 📚")
st.markdown(f"*Your AI Research Assistant (Powered by NotebookLM-style RAG)*")

# Sidebar
with st.sidebar:
    st.header("Sources")
    uploaded_files = st.file_uploader(
        "Upload Documents", 
        type=["pdf", "epub", "html"], 
        accept_multiple_files=True
    )
    
    st.divider()
    
    st.header("Settings")
    model_name = st.selectbox("LLM Model", [config.DEFAULT_MODEL_FILENAME])
    
    gpu_layers = st.slider("GPU Layers (Offload)", 0, 100, config.N_GPU_LAYERS)

# Main Area
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Chat input
if prompt := st.chat_input("Ask a research question..."):
    # Add user message to chat history
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Placeholder for AI response
    with st.chat_message("assistant"):
        st.info("Searching through knowledge base...")
        # TODO: Connect to RAG processing
        response = "I haven't been connected to the brain yet, but I'm ready!"
        st.markdown(response)
    
    st.session_state.messages.append({"role": "assistant", "content": response})
