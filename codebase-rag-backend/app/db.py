import os
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from motor.core import AgnosticDatabase
from dotenv import load_dotenv
from urllib.parse import urlparse
from fastapi import HTTPException, status

# Load environment variables
load_dotenv()

MONGODB_URL = os.getenv("MONGODB_URL")
if not MONGODB_URL:
    raise ValueError("MONGODB_URL environment variable not set.")

# --- Database Name Parsing ---
# Try to get DB name from the URL path (e.g., mongodb://.../my_db)
# Fallback to a default name if not present.
try:
    parsed_url = urlparse(MONGODB_URL)
    DB_NAME = parsed_url.path.lstrip('/')
    if not DB_NAME:
        DB_NAME = "codebase_rag"
except Exception:
    DB_NAME = "codebase_rag"

# --- Global Client Variable ---
# This will be initialized by the lifespan event
db_client: AsyncIOMotorClient | None = None

async def init_db():
    """
    Initializes the database connection.
    This is called by the FastAPI lifespan manager.
    """
    global db_client
    print("Initializing database connection...")
    try:
        db_client = AsyncIOMotorClient(MONGODB_URL, serverSelectionTimeoutMS=5000)
        # Ping the server to ensure connection is valid
        await db_client.server_info()
        print("Database connection successful.")
    except Exception as e:
        print(f"Failed to connect to database: {e}")
        db_client = None
        # You might want to raise the exception to stop the app
        raise

async def close_db():
    """
    Closes the database connection.
    This is called by the FastAPI lifespan manager.
    """
    global db_client
    if db_client:
        print("Closing database connection...")
        db_client.close()
        db_client = None

async def get_database()-> AgnosticDatabase:
    """
    FastAPI dependency to get the database instance.
    Assumes init_db() has already been called.
    """
    global db_client
    if db_client is None:
        # This should not happen if the lifespan manager is working
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail="Database client not initialized. Check app lifespan."
        )
    return db_client[DB_NAME]

