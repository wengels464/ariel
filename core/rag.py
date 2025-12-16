import chromadb
from sentence_transformers import SentenceTransformer
import config
from typing import List, Dict, Any

class RAGManager:
    def __init__(self):
        from chromadb.config import Settings
        self.client = chromadb.PersistentClient(
            path=str(config.CHROMA_DB_DIR),
            settings=Settings(allow_reset=True)
        )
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

    def query(self, query_text: str, n_results: int = 5, distance_threshold: float = 1.5):
        """
        Query the database.
        distance_threshold: Cutoff for relevance (Lower is better for L2 distance).
                            1.5 is loose, 1.0 is strict, 0.5 is very strict.
        """
        query_embedding = self.embedder.encode([query_text]).tolist()
        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=n_results,
            include=['documents', 'metadatas', 'distances']
        )
        
        # Filter results based on distance
        filtered_results = {
            'documents': [[]],
            'metadatas': [[]],
            'distances': [[]]
        }
        
        if results['distances']:
            for i, dist in enumerate(results['distances'][0]):
                if dist <= distance_threshold:
                    filtered_results['documents'][0].append(results['documents'][0][i])
                    filtered_results['metadatas'][0].append(results['metadatas'][0][i])
                    filtered_results['distances'][0].append(dist)
        
        return filtered_results

    def clear_database(self) -> int:
        """
        Hard Reset using native ChromaDB reset.
        """
        try:
            self.client.reset()
            # We need to recreate the collection after reset
            self.collection = self.client.get_or_create_collection(name="ariel_docs")
            print("Database reset successfully via client.reset()")
            return 1
        except Exception as e:
            print(f"Reset failed: {e}")
            raise e
