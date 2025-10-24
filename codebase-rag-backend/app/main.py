import tempfile
import shutil
import git
import re
from typing import Annotated, List
from datetime import timedelta, datetime
from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from contextlib import asynccontextmanager
from typing import Annotated
from motor.core import AgnosticDatabase
from uuid import UUID
from uuid import uuid4
from fastapi import APIRouter
from pydantic import BaseModel


# --- NEW CORS IMPORT ---
from fastapi.middleware.cors import CORSMiddleware
# ------------------------

# Import the modular components
from .models import (
    RepoRequest,IngestRequest, IngestResponse, QueryRequest, QueryResponse, 
    UserCreate, UserBase, UserOut, UserInDB, Token,
    RepositoryInDB, RepositoryOut, ChatMessageInDB, ChatMessageOut
)
from . import github_processor
from . import vector_processor
from . import rag_processor
from . import auth
from . import db

from .vector_processor import load_models
from .rag_processor import init_rag_pipeline

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events.
    """
    # Startup: Initialize database connection
    await db.init_db()
    
     # 2. Load embedding models
    vector_processor.load_models()

    # 3. Initialize RAG pipeline
    rag_processor.init_rag_pipeline()
    
    yield  # Application runs here
    
    # Shutdown: Close database connection
    await db.close_db()

# --- FastAPI Application ---
app = FastAPI(
    title="Codebase RAG API",
    description="API with JWT Authentication and protected routes.",
    version="6.0.0",
    lifespan=lifespan
)

# --- Event Handlers for DB Connection ---
# @app.on_event("startup")
# async def startup_db_client():
#     await db.get_database()

# @app.on_event("shutdown")
# async def shutdown_db_client():
#     await db.close_mongo_connection()


# --- NEW CORS Configuration ---
origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",

]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# -----------------------------

# --- Dependency ---
# Convenience dependency to get the DB instance
DBDep = Annotated[AgnosticDatabase, Depends(db.get_database)]

# --- Phase 6: Authentication Endpoints ---

@app.get("/")
async def root():
    """Health check endpoint."""
    return {"message": "Codebase RAG API is running"}


@app.post("/register", response_model=UserOut)
async def register_user(user_in: UserCreate, db: DBDep):
    """
    Register a new user.
    """
    # Check if username already exists
    existing_user = await auth.get_user(db, user_in.username)
    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Username already registered",
        )
    
    # Check if email already exists
    existing_email = await db["users"].find_one({"email": user_in.email})
    if existing_email:
        raise HTTPException(
            status_code=400,
            detail="Email already registered",
        )
    
    # Hash password
    hashed_password = auth.get_password_hash(user_in.password)
    
    # Create user document as dict
    user_dict = {
        "username": user_in.username,
        "email": user_in.email,
        "hashed_password": hashed_password,
    }
    
    # Insert user into database
    result = await db["users"].insert_one(user_dict)
    
    # Retrieve the created user
    created_user = await db["users"].find_one({"_id": result.inserted_id})
    
    if not created_user:
        raise HTTPException(status_code=500, detail="Could not create user.")
    
    created_user["_id"] = str(created_user["_id"])
    # Return user data
    return UserOut(**created_user)

class LoginRequest(BaseModel):
    username: str
    password: str

@app.post("/token")
async def login_for_access_token(login_req: LoginRequest, db: DBDep):
    user = await auth.get_user(db, login_req.username)
    if not user or not auth.verify_password(login_req.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Invalid credentials")

    access_token = auth.create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}

# @app.post("/token", response_model=Token)
# async def login_for_access_token(
#     form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
#     db: DBDep
# ):
#     """
#     Login endpoint to get a JWT token.
#     Uses OAuth2PasswordRequestForm, so it expects 'username' and 'password'
#     in a form-data body.
#     """
#     user = await auth.get_user(db, form_data.username)
#     if not user or not auth.verify_password(form_data.password, user.hashed_password):
#         raise HTTPException(
#             status_code=status.HTTP_401_UNAUTHORIZED,
#             detail="Incorrect username or password",
#             headers={"WWW-Authenticate": "Bearer"},
#         )
    
#     access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
#     access_token = auth.create_access_token(
#         data={"sub": user.username}, expires_delta=access_token_expires
#     )
#     return {"access_token": access_token, "token_type": "bearer"}


# --- Protected API Endpoints ---

# We add `current_user` dependency to protect these routes.
# The user's info is now available if we need it (e.g., for Phase 7).
AuthUserDep = Annotated[UserInDB, Depends(auth.get_current_active_user)]

# @app.post("/ingest", response_model=IngestResponse)
# async def ingest_repository(
#     repo_request: RepoRequest,
#     current_user: AuthUserDep
# ):
#     """
#     (Protected) Ingests a new repository.
#     """
#     print(f"User '{current_user.username}' ingesting repo: {repo_request.github_url}")
#     repo_url = repo_request.github_url
#     temp_dir = tempfile.mkdtemp()

#     try:
#         print(f"Cloning repository from {repo_url} into {temp_dir}...")
#         git.Repo.clone_from(repo_url, temp_dir)
#         print("Repository cloned successfully.")
        
#         processed_files = github_processor.process_repository_files(temp_dir)
#         print(f"Processed {len(processed_files)} files.")

#         if not processed_files:
#             raise HTTPException(status_code=400, detail="No supported files found in the repository.")

#         vector_count, namespace = vector_processor.process_and_embed_files(
#             files=processed_files,
#             repo_url=repo_url
#         )

#         # TODO in Phase 7: Save this 'namespace' and 'repo_url' to DB
#         # associated with 'current_user.id'
        
#         return IngestResponse(
#             message="Repository ingested and embedded successfully.",
#             file_count=len(processed_files),
#             vector_count=vector_count,
#             namespace=namespace
#         )
#     except git.exc.GitCommandError as e:
#         raise HTTPException(status_code=400, detail=f"Failed to clone repository: {e.stderr}")
#     except Exception as e:
#         print(f"An unexpected error occurred: {e}")
#         raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {str(e)}")
#     finally:
#         # 4. Cleanup
#         if temp_dir and shutil.os.path.exists(temp_dir):
#             print(f"Cleaning up temporary directory: {temp_dir}")
#             shutil.rmtree(temp_dir, onerror=github_processor.handle_remove_readonly)
#             print("Cleanup complete.")

# @app.post("/query", response_model=QueryResponse)
# async def query_repository(
#     query_request: QueryRequest,
#     current_user: AuthUserDep
# ):
#     """
#     (Protected) Queries an indexed repository.
#     """
#     print(f"User '{current_user.username}' querying namespace: {query_request.namespace}")
#     try:
#         print(f"Received query: '{query_request.query}' for namespace: '{query_request.namespace}'")
        
#         result = rag_processor.query_rag(
#             query=query_request.query,
#             namespace=query_request.namespace
#         )

#         # TODO in Phase 8: Save this Q&A to MongoDB for this user
#         # e.g., db["messages"].insert_one({"user_id": current_user.id, "namespace": query_request.namespace, ...})

#         return QueryResponse(
#             answer=result["answer"],
#             context_used=result["context_used"]
#         )
#     except Exception as e:
#         print(f"Error during query processing: {e}")
#         raise HTTPException(status_code=500, detail=f"An error occurred while processing your query: {str(e)}")

# --- Core RAG Endpoints (Protected) ---

@app.post("/ingest", response_model=IngestResponse)
async def ingest_repository(
    ingest_request: IngestRequest, 
    current_user: UserInDB = Depends(auth.get_current_active_user),
    database=Depends(db.get_database)
):
    """
    Ingests a GitHub repository.
    1. Clones the repo.
    2. Processes and chunks files.
    3. Generates embeddings and stores them in Pinecone with a unique namespace.
    4. Saves repository metadata to MongoDB.
    """
    try:
        # Generate a unique namespace for this ingestion
        namespace = str(uuid4())
        
        # 1. Clone repo and process files
        print(f"Ingesting {ingest_request.github_url}...")
        file_contents = github_processor.clone_and_process_repo(ingest_request.github_url)
        
        if not file_contents:
            raise HTTPException(status_code=400, detail="Could not process or find supported files in the repository.")

        # 2. Embed and store in Pinecone
        print(f"Embedding {len(file_contents)} files for namespace {namespace}...")
        vector_count = vector_processor.embed_and_store(file_contents, namespace)
        print("Embedding complete.")
        
        # 3. Save repository metadata to MongoDB
        repo_name = re.search(r"github\.com/([^/]+/[^/]+)", ingest_request.github_url).group(1)
        
        repo_doc = {
            "_id": str(uuid4()),
            "github_url": ingest_request.github_url,
            "name": repo_name,
            "namespace": namespace,
            "user_id": current_user.id,
            "created_at": datetime.utcnow()
        }
        
        await database["repositories"].insert_one(repo_doc)
        
        return IngestResponse(
            message=f"Repository '{repo_name}' ingested successfully.",
            file_count=len(file_contents),
            vector_count=vector_count,
            namespace=namespace,
            repo_id=repo_doc["_id"]
        )

    except Exception as e:
        print(f"Error during ingestion: {e}")
        raise HTTPException(status_code=500, detail=f"An error occurred: {str(e)}")

@app.post("/query", response_model=QueryResponse)
async def query_repository(
    query_request: QueryRequest, 
    current_user: UserInDB = Depends(auth.get_current_active_user),
    database=Depends(db.get_database)
):
    """
    Queries an indexed repository.
    """
    try:
        # 1. Save user's message to history
        user_message = ChatMessageInDB(
            _id=str(uuid4()),
            repo_id=query_request.repo_id,
            user_id=current_user.id,
            role="user",
            content=query_request.query,
            created_at=datetime.utcnow()
        )
        await database["messages"].insert_one(user_message.model_dump(by_alias=True))
        
        # 2. Get RAG answer
        print(f"Querying namespace {query_request.namespace} with: {query_request.query}")
        result = rag_processor.query_rag_pipeline(query_request.query, query_request.namespace)
        
        print(f"RAG result type: {type(result)}")  # DEBUG
        print(f"Sources type: {type(result.get('sources', []))}")  # DEBUG
        print(f"Sources content: {result.get('sources', [])}")  # DEBUG
        
        answer = result.get("answer", "No answer found.")
        sources_raw = result.get("sources", [])
        
        # 3. Convert sources to SourceInfo objects explicitly
        from .models import SourceInfo
        sources = []
        for source in sources_raw:
            if isinstance(source, dict):
                sources.append(SourceInfo(**source))
            elif isinstance(source, str):
                # Fallback if somehow it's a string
                sources.append(SourceInfo(file_path=source, score=0.0))
        
        # 4. Save AI's message to history
        ai_message = ChatMessageInDB(
            _id=str(uuid4()),
            repo_id=query_request.repo_id,
            user_id=current_user.id,
            role="ai",
            content=answer,
            created_at=datetime.utcnow()
        )
        await database["messages"].insert_one(ai_message.model_dump(by_alias=True))

        print("Query complete.")
        
        # 5. Return properly structured response
        return QueryResponse(
            answer=answer,
            sources=sources
        )
        
    except Exception as e:
        print(f"Error during query: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"An error occurred: {str(e)}")


@app.get("/repositories", response_model=List[RepositoryOut])
async def get_user_repositories(
    current_user: UserInDB = Depends(auth.get_current_active_user),
    database=Depends(db.get_database)
):
    """
    Get all repositories indexed by the current user.
    """
    repos = []
    cursor = database["repositories"].find({"user_id": current_user.id})
    async for repo in cursor:
        repos.append(RepositoryOut.model_validate(repo))
    return repos

@app.get("/repositories/{repo_id}", response_model=RepositoryOut)
async def get_repository(
    repo_id: str,
    current_user: UserInDB = Depends(auth.get_current_active_user),
    database=Depends(db.get_database)
):
    """
    Get details for a single repository.
    """
    repo = await database["repositories"].find_one({"_id": repo_id, "user_id": current_user.id})
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found or user does not have access")
    return RepositoryOut.model_validate(repo)

@app.get("/repositories/{repo_id}/messages", response_model=List[ChatMessageOut])
async def get_repository_messages(
    repo_id: str,
    current_user: UserInDB = Depends(auth.get_current_active_user),
    database=Depends(db.get_database)
):
    """
    Get the full chat history for a specific repository.
    """
    messages = []
    # Find messages linked to this repo AND this user, sort by creation time
    cursor = database["messages"].find(
        {"repo_id": repo_id, "user_id": current_user.id}
    ).sort("created_at", 1) # 1 for ascending order
    
    async for msg in cursor:
        messages.append(ChatMessageOut.model_validate(msg))
    
    return messages


@app.get("/")
def read_root():
    return {"message": "Codebase RAG API is running. Use /register, /token, /ingest, /query."}

@app.get("/debug/test-rag")
async def test_rag():
    """Debug endpoint to test RAG output format"""
    result = rag_processor.query_rag_pipeline(
        "What is this project about?",
        "your-test-namespace"
    )
    return {
        "result_type": str(type(result)),
        "sources_type": str(type(result.get('sources', []))),
        "sources_content": result.get('sources', []),
        "first_source_type": str(type(result.get('sources', [])[0])) if result.get('sources') else "no sources"
    }



