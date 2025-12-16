import os
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).parent.absolute()
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
CHROMA_DB_DIR = DATA_DIR / "chroma_db"

# Create directories if they don't exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
MODELS_DIR.mkdir(parents=True, exist_ok=True)
CHROMA_DB_DIR.mkdir(parents=True, exist_ok=True)

# Application Settings
APP_NAME = "Ariel"
VERSION = "0.1.0"

# Model Settings
# User should download a GGUF model to the models directory
# Example: https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF
DEFAULT_MODEL_FILENAME = "mistral-7b-instruct-v0.2.Q4_K_M.gguf"
MODEL_PATH = MODELS_DIR / DEFAULT_MODEL_FILENAME

# RAG Settings
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"  # Fast and efficient

# Device Settings
# Set to -1 for CPU, or number of GPU layers to offload
N_GPU_LAYERS = 35  # Adjust based on VRAM (GTX 1070 has 8GB, usually fits ~30-40 layers of 7B Q4)
