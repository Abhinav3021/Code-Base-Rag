from pydantic import BaseModel, Field, ConfigDict, model_validator
from typing import List
from uuid import UUID
from datetime import datetime

# --- Ingestion Models (Phase 1 & 2) ---

class RepoRequest(BaseModel):
    """Defines the expected structure for the repository ingestion request."""
    github_url: str

class FileContent(BaseModel):
    """Represents the content of a single processed file."""
    file_path: str
    content: str
    
class IngestRequest(BaseModel):
    github_url: str
class IngestResponse(BaseModel):
    """Defines the response for a successful ingestion and embedding."""
    message: str
    file_count: int
    vector_count: int
    namespace: str

# --- Query Models (Phase 3) ---

class SourceInfo(BaseModel):
    """Information about a source file"""
    file_path: str = Field(..., description="Path to the source file")
    score: float = Field(default=0.0, description="Relevance score")
    
    model_config = ConfigDict(from_attributes=True)

class QueryRequest(BaseModel):
    """Request model for querying"""
    query: str = Field(..., min_length=1)
    namespace: str
    repo_id: str

class QueryResponse(BaseModel):
    """Response model for query"""
    answer: str
    sources: List[SourceInfo] = Field(default_factory=list)
    
    model_config = ConfigDict(from_attributes=True)



# --- Authentication Models (Phase 6) ---

class UserBase(BaseModel):
    """Base user model, all fields are optional."""
    username: str | None = None
    email: str | None = None

class UserCreate(UserBase):
    """Model for creating a new user. Password is required."""
    username: str
    email: str
    password: str

class UserInDB(UserBase):
    """
    Model for a user as stored in the database.
    Includes hashed password and a unique ID.
    """
    username: str
    email: str
    hashed_password: str
    id: str = Field(..., alias="_id")  # Map 'id' to MongoDB's '_id'

class UserOut(BaseModel):
    """Model for returning user data (omits password)."""
    id: str = Field(..., alias="_id")
    username: str
    email: str

class Token(BaseModel):
    """Response model for the /token (login) endpoint."""
    access_token: str
    token_type: str

class TokenData(BaseModel):
    """Data model for the contents (payload) of a JWT."""
    username: str | None = None


# --- Repository Models (Phase 7) ---
class RepositoryBase(BaseModel):
    github_url: str
    namespace: str
    user_id: str
    name: str # e.g., "react-hook-form"
    created_at: datetime = Field(default_factory=datetime.utcnow)

class RepositoryInDB(RepositoryBase):
    id: str = Field(..., alias="_id")

    class Config:
        populate_by_name = True

from datetime import datetime
from pydantic import BaseModel, Field, model_validator

class RepositoryOut(BaseModel):
    id: str = Field(..., alias="_id")
    github_url: str
    namespace: str
    name: str
    created_at: datetime
    repo_id: str | None = None

    @model_validator(mode="before")
    @classmethod
    def set_repo_id(cls, values):
        # Copy _id → repo_id before validation
        if "_id" in values and "repo_id" not in values:
            values["repo_id"] = values["_id"]
        return values



class ChatMessageBase(BaseModel):
    repo_id: str
    user_id: str
    role: str # "user" or "ai"
    content: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

class ChatMessageInDB(ChatMessageBase):
    id: str = Field(..., alias="_id")

    class Config:
        populate_by_name = True

class ChatMessageOut(BaseModel):
    id: str = Field(..., alias="_id")
    role: str
    content: str
    created_at: datetime

    class Config:
        populate_by_name = True



