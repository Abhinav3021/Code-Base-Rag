import tempfile
import shutil
import git
from fastapi import FastAPI, HTTPException

# Import the modular components
from .models import RepoRequest, IngestResponse
from . import github_processor
from . import vector_processor

# --- FastAPI Application ---
app = FastAPI(
    title="Codebase RAG API - Phase 2",
    description="API to ingest a GitHub repo, process files, create vector embeddings, and store in Pinecone.",
    version="2.0.0",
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
        # --- 1. Clone the Repository ---
        print(f"Cloning repository from {repo_url} into {temp_dir}...")
        git.Repo.clone_from(repo_url, temp_dir)
        print("Repository cloned successfully.")

        # --- 2. Process Files to Extract Content ---
        processed_files = github_processor.process_repository_files(temp_dir)
        print(f"Processed {len(processed_files)} files.")

        if not processed_files:
            raise HTTPException(status_code=400, detail="No supported files found in the repository.")

        # --- 3. Generate Embeddings and Upsert to Pinecone ---
        vector_count, namespace = vector_processor.process_and_embed_files(
            files=processed_files,
            repo_url=repo_url
        )

        # --- 4. Return the Response ---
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
        # --- 5. Cleanup ---
        if temp_dir and shutil.os.path.exists(temp_dir):
            print(f"Cleaning up temporary directory: {temp_dir}")
            shutil.rmtree(temp_dir, onerror=github_processor.handle_remove_readonly)
            print("Cleanup complete.")


@app.get("/")
def read_root():
    """A simple root endpoint to confirm the server is running."""
    return {"message": "Codebase RAG API is running. Use the /ingest endpoint to process a repository."}

