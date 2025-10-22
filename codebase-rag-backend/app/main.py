import tempfile
import shutil
import git
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

# Import the modular components
from .models import RepoRequest, IngestResponse, QueryRequest, QueryResponse
from . import github_processor
from . import vector_processor
from . import rag_processor  # Import the new RAG processor

# --- FastAPI Application ---
app = FastAPI(
    title="Codebase RAG API - Phase 3",
    description="API to ingest a GitHub repo, process files, create vector embeddings, and answer questions using RAG.",
    version="3.0.0",
)

# --- CORS Configuration ---
# Define the origins that are allowed to make requests.
# We'll allow our Next.js development server.
origins = [
    "http://localhost:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods (GET, POST, etc.)
    allow_headers=["*"],  # Allows all headers
)

# --- API Endpoints ---

@app.post("/ingest", response_model=IngestResponse)
async def ingest_repository(repo_request: RepoRequest):
    """
    API endpoint to clone a repo, process its files, generate embeddings,
    and store them in a Pinecone vector database.
    """
    repo_url = repo_request.github_url
    temp_dir = tempfile.mkdtemp()

    try:
        # 1. Clone
        print(f"Cloning repository from {repo_url} into {temp_dir}...")
        git.Repo.clone_from(repo_url, temp_dir)
        print("Repository cloned successfully.")

        # 2. Process Files
        processed_files = github_processor.process_repository_files(temp_dir)
        print(f"Processed {len(processed_files)} files.")

        if not processed_files:
            raise HTTPException(status_code=400, detail="No supported files found in the repository.")

        # 3. Embed and Upsert
        vector_count, namespace = vector_processor.process_and_embed_files(
            files=processed_files,
            repo_url=repo_url
        )

        return IngestResponse(
            message="Repository ingested and embedded successfully.",
            file_count=len(processed_files),
            vector_count=vector_count,
            namespace=namespace
        )

    except git.exc.GitCommandError as e:
        raise HTTPException(status_code=400, detail=f"Failed to clone repository: {e.stderr}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {str(e)}")
    finally:
        # 4. Cleanup
        if temp_dir and shutil.os.path.exists(temp_dir):
            print(f"Cleaning up temporary directory: {temp_dir}")
            shutil.rmtree(temp_dir, onerror=github_processor.handle_remove_readonly)
            print("Cleanup complete.")

@app.post("/query", response_model=QueryResponse)
async def query_repository(query_request: QueryRequest):
    """
    API endpoint to answer questions about an ingested repository
    using the RAG pipeline.
    """
    try:
        print(f"Received query: '{query_request.query}' for namespace: '{query_request.namespace}'")
        
        result = rag_processor.query_rag(
            query=query_request.query,
            namespace=query_request.namespace
        )
        
        return QueryResponse(
            answer=result["answer"],
            context_used=result["context_used"]
        )
    except Exception as e:
        print(f"Error during query processing: {e}")
        raise HTTPException(status_code=500, detail=f"An error occurred while processing your query: {str(e)}")


@app.get("/")
def read_root():
    """A simple root endpoint to confirm the server is running."""
    return {"message": "Codebase RAG API is running. Use /ingest to process a repo and /query to ask questions."}

