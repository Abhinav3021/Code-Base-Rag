from pydantic import BaseModel
from typing import List

class RepoRequest(BaseModel):
    """Defines the expected structure for the repository ingestion request."""
    github_url: str

class FileContent(BaseModel):
    """Represents the content of a single processed file."""
    file_path: str
    content: str

class IngestResponse(BaseModel):
    """Defines the response for a successful ingestion and embedding."""
    message: str
    file_count: int
    vector_count: int
    namespace: str

