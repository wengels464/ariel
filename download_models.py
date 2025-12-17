import os
import requests
from pathlib import Path
from tqdm import tqdm

MODEL_URL = "https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/mistral-7b-instruct-v0.2.Q4_K_M.gguf"
MODEL_DIR = Path("d:/Desktop/ariel/models")
MODEL_FILENAME = "mistral-7b-instruct-v0.2.Q4_K_M.gguf"
MODEL_PATH = MODEL_DIR / MODEL_FILENAME

def download_model():
    if not MODEL_DIR.exists():
        print(f"📁 Creating directory: {MODEL_DIR}")
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        
    print(f"📥 Downloading Model: {MODEL_FILENAME}...")
    print(f"   URL: {MODEL_URL}")
    
    try:
        response = requests.get(MODEL_URL, stream=True)
        response.raise_for_status()
        
        total_size = int(response.headers.get('content-length', 0))
        block_size = 1024 # 1KB
        
        with open(MODEL_PATH, 'wb') as file, tqdm(
            desc=MODEL_FILENAME,
            total=total_size,
            unit='iB',
            unit_scale=True,
            unit_divisor=1024,
        ) as bar:
            for data in response.iter_content(block_size):
                size = file.write(data)
                bar.update(size)
                
        print("\n✅ Model downloaded successfully.")
        
    except Exception as e:
        print(f"\n❌ Download failed: {e}")
        if MODEL_PATH.exists():
            os.remove(MODEL_PATH) # Cleanup partial file

if __name__ == "__main__":
    download_model()
