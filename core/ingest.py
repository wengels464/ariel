import fitz  # PyMuPDF
import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
from typing import List, Dict, Any
import os

class DocumentLoader:
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.filename = os.path.basename(file_path)

    def load(self) -> List[Dict[str, Any]]:
        """
        Load document and return a list of text chunks with metadata.
        """
        raise NotImplementedError

class PDFLoader(DocumentLoader):
    def load(self) -> List[Dict[str, Any]]:
        doc = fitz.open(self.file_path)
        documents = []
        for page_num, page in enumerate(doc):
            text = page.get_text()
            if text.strip():
                documents.append({
                    "content": text,
                    "metadata": {
                        "source": self.filename,
                        "page": page_num + 1,
                        "type": "pdf"
                    }
                })
        return documents

class EpubLoader(DocumentLoader):
    def load(self) -> List[Dict[str, Any]]:
        book = epub.read_epub(self.file_path)
        documents = []
        for item in book.get_items():
            if item.get_type() == ebooklib.ITEM_DOCUMENT:
                content = item.get_content()
                soup = BeautifulSoup(content, 'html.parser')
                text = soup.get_text()
                if text.strip():
                    documents.append({
                        "content": text,
                        "metadata": {
                            "source": self.filename,
                            "chapter": item.get_name(),
                            "type": "epub"
                        }
                    })
        return documents

def get_loader(file_path: str) -> DocumentLoader:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        return PDFLoader(file_path)
    elif ext == ".epub":
        return EpubLoader(file_path)
    # Add HTML loader here
    else:
        raise ValueError(f"Unsupported file type: {ext}")
