# KB/retriever.py
import chromadb
from sentence_transformers import SentenceTransformer
from pathlib import Path

embedder = SentenceTransformer("all-MiniLM-L6-v2")
SCRIPT_DIR = Path(__file__).resolve().parent
client = chromadb.PersistentClient(path=str(SCRIPT_DIR / "chroma_db"))

def get_relevant_context(query: str, collection_name: str = "report", n=3) -> str:
    """
    Retrieve context from the specified collection: 'report' or 'x_reports'.
    """
    collection = client.get_or_create_collection(collection_name)
    embedding = embedder.encode(query).tolist()
    
    results = collection.query(
        query_embeddings=[embedding],
        n_results=n
    )
    
    chunks = results["documents"][0]
    return "\n\n".join(chunks)
