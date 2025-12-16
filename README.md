# Ariel 🧜‍♀️📚

**Local, GPU-Accelerated Deep Research Assistant**

Ariel is a privacy-first research agent designed to help you navigate complex academic topics without relying on cloud APIs or paid subscriptions. It runs entirely on your local machine, utilizing your GPU for fast inference and a local vector database for semantic search.

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.10+-yellow.svg)
![GPU](https://img.shields.io/badge/GPU-NVIDIA%20CUDA-green.svg)

---

## 🚀 Key Features

* **🧠 Local & Private**: No data leaves your machine. Your documents and queries are yours alone.
* **⚡ GPU Accelerated**: Optimized for consumer GPUs (e.g., GTX 1070) using `llama-cpp-python` and CUDA 12.1.
* **🔍 Semantic RAG**: Uses vector embeddings (`all-MiniLM-L6-v2`) to find *concepts*, not just keywords.
* **🔓 Autonomous Retrieval**:
  * **Sci-Hub Integration**: Automatically fetches PDFs for DOIs.
  * **LibGen Fallback**: If Sci-Hub is blocked (Captcha/403), Ariel seamlessly retrieves the paper from LibGen Scimag.
* **🛡️ Singleton Guard**: Prevents "Video Memory (VRAM) Exhaustion" by ensuring only one instance of the AI engine runs at a time.
* **🗑️ Nuclear Reset**: One-click wipe of the knowledge base to switch research topics instantly.

---

## 📦 Installation

### Option 1: The "Portable" Way (Recommended)

We provide a **One-Click Launcher** that handles environment setup for you.

1. **Download & Unzip** the latest [Release](https://github.com/StartDust/ariel/releases).
2. **Double-click `Ariel.bat`**.
3. The script will:
    * Create a hidden virtual environment (`.venv`).
    * Install all dependencies (including correct CUDA drivers).
    * Launch the Web UI in your browser.

### Option 2: Manual Setup (for Developers)

Pre-requisites: Python 3.10+, NVIDIA GPU with updated drivers.

```bash
# 1. Clone the repo
git clone https://github.com/StartDust/ariel.git
cd ariel

# 2. Create Venv
python -m venv .venv
.venv\Scripts\activate

# 3. Install GPU-enabled Llama.cpp (Critical Step!)
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu121

# 4. Install other requirements
pip install -r requirements.txt

# 5. Run
streamlit run app.py
```

---

## 📖 Usage Guide

### 1. Build Your Knowledge Base

* **Upload Documents**: Drag & Drop PDF, EPUB, or HTML files into the sidebar.
* **Fetch Papers**: Paste a DOI (e.g., `10.2307/20039280`) into the "Add from DOI" box. Ariel will download and ingest it automatically.

### 2. Chat & Research

* **Ask Anything**: "What are MacIntyre's views on emotivism?"
* **Inspect Context**: Expand the "Inspect Retrieved Context" dropdown to see exactly which paragraphs Ariel is reading.
* **Adjust Sensitivity**: Use the **Relevance Cutoff** slider in the sidebar.
  * *1.5 (Loose)*: Good for broad exploration.
  * *0.8 (Strict)*: Only precise matches will be used.

### 3. Reset

* Moving to a new topic? Click **🗑️ Reset Knowledge Base** to wipe the memory and start fresh.

---

## 🛠️ Troubleshooting

* **"Model Failed to Load"**: This usually means VRAM is full.
  * *Fix*: The `Ariel.bat` launcher now includes a **Process Guard** that automatically kills zombie processes. Just close the window and run `Ariel.bat` again.
* **Sci-Hub Failures**: Sci-Hub mirrors change often.
  * *Fix*: Ariel allows `LibGen` fallback. If both fail, download the PDF manually and drag it into the "Upload" box.
* **GPU Not Used**:
  * *Check*: Ensure you installed `llama-cpp-python` with the `--extra-index-url` flag as shown above.

---

## 🏗️ Architecture

* **UI**: [Streamlit](https://streamlit.io/)
* **LLM Runtime**: [Llama.cpp](https://github.com/abetlen/llama-cpp-python) (GGUF Format)
* **Vector DB**: [ChromaDB](https://www.trychroma.com/)
* **Embeddings**: `sentence-transformers/all-MiniLM-L6-v2`
