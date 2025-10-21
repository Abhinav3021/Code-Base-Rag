import os
import hashlib
from typing import List
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec
from sentence_transformers import SentenceTransformer
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .models import FileContent

# --- Load Environment Variables ---
load_dotenv()

# --- Initialize Clients ---
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME")

if not PINECONE_API_KEY or not PINECONE_INDEX_NAME:
    raise ValueError("Pinecone API key and index name must be set in the .env file.")

# Initialize Pinecone client
pc = Pinecone(api_key=PINECONE_API_KEY)

# Initialize Sentence Transformer model for embeddings
# 'all-MiniLM-L6-v2' is a good starting point: fast and effective.
# The model runs locally on your machine.
model = SentenceTransformer('all-MiniLM-L6-v2')
EMBEDDING_DIMENSION = model.get_sentence_embedding_dimension()

# --- Text Processing Configuration ---
# Langchain's text splitter is effective for code, as it splits on common characters like newlines, etc.
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,  # The maximum size of each chunk
    chunk_overlap=200, # The number of characters to overlap between chunks
    length_function=len,
)

def create_pinecone_index_if_not_exists():
    """Checks if the Pinecone index exists and creates it if it doesn't."""
    if PINECONE_INDEX_NAME not in pc.list_indexes().names():
        print(f"Index '{PINECONE_INDEX_NAME}' not found. Creating a new one...")
        pc.create_index(
            name=PINECONE_INDEX_NAME,
            dimension=EMBEDDING_DIMENSION,
            metric="cosine",  # Cosine similarity is common for text embeddings
            spec=ServerlessSpec(
                cloud='aws',
                region='us-east-1'
            )
        )
        print(f"Index '{PINECONE_INDEX_NAME}' created successfully.")
    else:
        print(f"Index '{PINECONE_INDEX_NAME}' already exists.")

def process_and_embed_files(files: List[FileContent], repo_url: str) -> int:
    """
    Processes file content, creates embeddings, and upserts them to Pinecone.

    Args:
        files: A list of FileContent objects.
        repo_url: The URL of the repository, used to create a unique namespace.

    Returns:
        The total number of vectors upserted into Pinecone.
    """
    create_pinecone_index_if_not_exists()
    index = pc.Index(PINECONE_INDEX_NAME)

    # Create a unique, deterministic namespace for the repository
    # This keeps vectors from different repos isolated.
    namespace = hashlib.sha256(repo_url.encode('utf-8')).hexdigest()
    print(f"Using namespace: {namespace} for repo: {repo_url}")

    total_vectors_upserted = 0
    batch_size = 100 # Upsert vectors in batches for efficiency

    for file in files:
        print(f"Processing and embedding file: {file.file_path}...")
        
        # 1. Chunk the file content
        chunks = text_splitter.split_text(file.content)
        
        if not chunks:
            continue

        # 2. Generate embeddings for the chunks
        embeddings = model.encode(chunks, show_progress_bar=False).tolist()

        # 3. Prepare vectors for Pinecone upsert
        vectors_to_upsert = []
        for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
            vector_id = f"{file.file_path}-{i}"
            metadata = {
                "file_path": file.file_path,
                "chunk_number": i,
                "text": chunk # Storing the original text is crucial for RAG
            }
            vectors_to_upsert.append((vector_id, embedding, metadata))

        # 4. Upsert vectors to Pinecone in batches
        for i in range(0, len(vectors_to_upsert), batch_size):
            batch = vectors_to_upsert[i:i + batch_size]
            index.upsert(vectors=batch, namespace=namespace)
            total_vectors_upserted += len(batch)

    print(f"Finished processing. Upserted {total_vectors_upserted} vectors to namespace '{namespace}'.")
    return total_vectors_upserted, namespace
