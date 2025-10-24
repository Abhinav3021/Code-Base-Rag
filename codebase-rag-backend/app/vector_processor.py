import os
from pinecone import Pinecone, ServerlessSpec
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv
from typing import List, Dict, Generator

# --- Global Variables ---
# These will be initialized by load_models()
pinecone_client: Pinecone = None
index = None
model: SentenceTransformer = None


# --- Model & DB Initialization ---

def load_models():
    """
    Initializes the Pinecone client, gets the index,
    and loads the SentenceTransformer model into memory.
    This is called once at startup by main.py's lifespan.
    """
    global pinecone_client, index, model, PINECONE_INDEX_NAME

    load_dotenv()
    PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
    PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME")
    
    
    if not PINECONE_API_KEY or not PINECONE_INDEX_NAME:
        raise ValueError("PINECONE_API_KEY and PINECONE_INDEX_NAME must be set in .env")

    # 1. Initialize Pinecone client
    pinecone_client = Pinecone(api_key=PINECONE_API_KEY)
    
    # 2. Check if index exists, create if not
    if PINECONE_INDEX_NAME not in pinecone_client.list_indexes().names():
        print(f"Creating index {PINECONE_INDEX_NAME}...")
        pinecone_client.create_index(
            name=PINECONE_INDEX_NAME,
            dimension=384,  # Dimension for 'all-MiniLM-L6-v2'
            metric='cosine',
            spec=ServerlessSpec(
                cloud='aws',
                region='us-east-1' 
            )
        )
        print("Index created.")

    # 3. Get the index
    index = pinecone_client.Index(PINECONE_INDEX_NAME)
    
    # 4. Load the embedding model
    # Using a lightweight, effective model
    model = SentenceTransformer('all-MiniLM-L6-v2')
    
    print("Pinecone client and SentenceTransformer model loaded.")

# --- Text Processing ---

def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200) -> List[str]:
    """
    Splits text into overlapping chunks.
    Simple chunking by characters.
    """
    if not text:
        return []
    
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += (chunk_size - overlap)
    return chunks

# --- Batch Generator for Pinecone ---
def batch_generator(data: List[Dict], batch_size: int) -> Generator[List[Dict], None, None]:
    """Yields batches of data for Pinecone upsert."""
    for i in range(0, len(data), batch_size):
        yield data[i:i + batch_size]

# --- Main Embedding Function ---

def embed_and_store(file_contents: Dict[str, str], namespace: str) -> int:
    """
    Generates embeddings for file contents and upserts them into Pinecone.

    Args:
        file_contents: A dictionary {file_path: content}.
        namespace: The unique Pinecone namespace for this repo.

    Returns:
        The total number of vectors upserted.
    """
    if model is None or index is None:
        raise Exception("Models not loaded. Call load_models() first.")
        
    all_vectors = []
    vector_id_counter = 0

    print(f"Starting embedding for {len(file_contents)} files...")

    for file_path, content in file_contents.items():
        # 1. Chunk the content
        text_chunks = chunk_text(content)
        
        if not text_chunks:
            continue
            
        # 2. Generate embeddings for all chunks in this file
        try:
            embeddings = model.encode(text_chunks, show_progress_bar=False)
        except Exception as e:
            print(f"Error encoding chunks for {file_path}: {e}")
            continue

        # 3. Prepare vectors for Pinecone
        for i, chunk in enumerate(text_chunks):
            vector_id = f"{namespace}-{vector_id_counter}"
            vector_id_counter += 1
            
            vector = {
                "id": vector_id,
                "values": embeddings[i].tolist(),
                "metadata": {
                    "file_path": file_path,
                    "chunk_index": i,
                    "text_chunk": chunk 
                }
            }
            all_vectors.append(vector)

    print(f"Generated {len(all_vectors)} vectors.")

    # 4. Upsert to Pinecone in batches
    if not all_vectors:
        print("No vectors generated.")
        return 0

    print(f"Upserting vectors to Pinecone index '{PINECONE_INDEX_NAME}' in namespace '{namespace}'...")
    try:
        total_upserted = 0
        # Upsert in batches of 100 (Pinecone limit)
        for batch in batch_generator(all_vectors, batch_size=100):
            upsert_response = index.upsert(vectors=batch, namespace=namespace)
            total_upserted += upsert_response['upserted_count']
        
        print(f"Successfully upserted {total_upserted} vectors.")
        return total_upserted
        
    except Exception as e:
        print(f"Error upserting vectors to Pinecone: {e}")
        raise

# Example of how to get embeddings for a single query (used in rag_processor)
def get_query_embedding(query: str) -> List[float]:
    """Generates an embedding for a single query string."""
    if model is None:
        raise Exception("Models not loaded. Call load_models() first.")
    
    embedding = model.encode(query)
    return embedding.tolist()

