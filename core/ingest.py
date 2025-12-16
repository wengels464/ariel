import fitz  # PyMuPDF
import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
from typing import List, Dict, Any
import os

from langchain_text_splitters import RecursiveCharacterTextSplitter

class DocumentLoader:
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.filename = os.path.basename(file_path)
        # 1000 chars ~ 200-250 tokens. 200 char overlap ensures context continuity.
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""]
        )

    def load(self) -> List[Dict[str, Any]]:
        """
        Load document and return a list of text chunks with metadata.
        """
        raise NotImplementedError

    def process_text(self, text: str, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Helper to split text and wrap in metadata"""
        chunks = self.splitter.split_text(text)
        return [{"content": chunk, "metadata": metadata} for chunk in chunks]

class PDFLoader(DocumentLoader):
    def load(self) -> List[Dict[str, Any]]:
        doc = fitz.open(self.file_path)
        documents = []
        for page_num, page in enumerate(doc):
            text = page.get_text()
            if text.strip():
                # Pass page-level metadata. Ideally we'd split *across* pages but this is a good start.
                meta = {
                    "source": self.filename,
                    "page": page_num + 1,
                    "type": "pdf"
                }
                documents.extend(self.process_text(text, meta))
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
                    meta = {
                        "source": self.filename,
                        "chapter": item.get_name(),
                        "type": "epub"
                    }
                    documents.extend(self.process_text(text, meta))
        return documents

class HTMLLoader(DocumentLoader):
    def load(self) -> List[Dict[str, Any]]:
        with open(self.file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        soup = BeautifulSoup(content, 'html.parser')
        
        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()
            
        text = soup.get_text(separator="\n") # Better than default join
        
        # Clean up excessive whitespace but preserve paragraph structure
        lines = (line.strip() for line in text.splitlines())
        text = '\n'.join(chunk for chunk in lines if chunk)
        
        meta = {
            "source": self.filename,
            "type": "html"
        }
        return self.process_text(text, meta)

def get_loader(file_path: str) -> DocumentLoader:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        return PDFLoader(file_path)
    elif ext == ".epub":
        return EpubLoader(file_path)
    elif ext in [".html", ".htm"]:
        return HTMLLoader(file_path)
    else:
        raise ValueError(f"Unsupported file type: {ext}")
