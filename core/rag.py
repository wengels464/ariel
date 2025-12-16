import chromadb
from sentence_transformers import SentenceTransformer
import config
from typing import List, Dict, Any

class RAGManager:
    def __init__(self):
        self.client = chromadb.PersistentClient(path=str(config.CHROMA_DB_DIR))
        self.collection = self.client.get_or_create_collection(name="ariel_docs")
        self.embedder = SentenceTransformer(config.EMBEDDING_MODEL_NAME)

    def add_documents(self, documents: List[Dict[str, Any]]):
        """
        Add documents to the vector database.
        documents: List of dicts with 'content' and 'metadata'.
        """
        # Generate unique IDs
        # In a real app, use UUIDs or hash of content
        import uuid
        ids = [str(uuid.uuid4()) for _ in documents]
        
        # Compute embeddings
        # SentenceTransformer encodes a list of texts
        texts = [doc['content'] for doc in documents]
        embeddings = self.embedder.encode(texts).tolist() # Convert to list for chroma
        
        metadatas = [doc['metadata'] for doc in documents]
        
        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            metadatas=metadatas,
            documents=texts
        )

    def query(self, query_text: str, n_results: int = 5):
        query_embedding = self.embedder.encode([query_text]).tolist()
        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=n_results
        )
        return results
