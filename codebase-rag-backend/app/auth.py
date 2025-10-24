import os
from datetime import datetime, timedelta, timezone
from typing import Annotated
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
import bcrypt
from motor.core import AgnosticDatabase
from pydantic import ValidationError

# Import models and db dependency
from . import db
from .models import UserInDB, TokenData

# --- Configuration ---
# Load from .env file
SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = "HS256"  # As defined
ACCESS_TOKEN_EXPIRE_MINUTES = 30  # As defined

# OAuth2 scheme
# This tells FastAPI "check for a token at the /token endpoint"
# but we will use it as a dependency to get the token from the header
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

TokenDep = Annotated[str, Depends(oauth2_scheme)]
DBDep = Annotated[AgnosticDatabase, Depends(db.get_database)]

# --- Password Utilities ---

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plain password against a hashed password."""
    # Convert strings to bytes
    password_bytes = plain_password.encode('utf-8')
    hashed_bytes = hashed_password.encode('utf-8')
    
    return bcrypt.checkpw(password_bytes, hashed_bytes)

def get_password_hash(password: str) -> str:
    """
    Hashes a plain password.
    bcrypt automatically handles the 72-byte limit.
    """
    # Encode the password string to bytes
    password_bytes = password.encode('utf-8')
    
    # Truncate to 72 bytes as required by bcrypt
    truncated_password_bytes = password_bytes[:72]
    
    # Generate salt and hash the password
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(truncated_password_bytes, salt)
    
    # Return as string
    return hashed.decode('utf-8')

# --- JWT Token Utilities ---

def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Creates a new JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        # Default expiration
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    
    if SECRET_KEY is None:
        raise RuntimeError("SECRET_KEY environment variable is not set.")
        
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

# --- User Utilities ---

async def get_user(db: AgnosticDatabase, username: str) -> UserInDB | None:
    """Retrieves a user from the database by username."""
    user_data = await db["users"].find_one({"username": username})
    if user_data:
        # Use Pydantic to parse the dict from MongoDB
        user_data["_id"] = str(user_data["_id"])
        return UserInDB(**user_data)
    return None

# --- Security Dependency ---

async def get_current_active_user(token: TokenDep, db: DBDep) -> UserInDB:
    """
    FastAPI dependency to get the current authenticated user.
    This function will be used to protect routes.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    if SECRET_KEY is None:
        raise RuntimeError("SECRET_KEY environment variable is not set for token validation.")

    try:
        # Decode the JWT
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        
        # 'sub' (subject) is our username
        username: str | None = payload.get("sub")
        if username is None:
            raise credentials_exception
            
        token_data = TokenData(username=username)
        
    except (JWTError, ValidationError):
        # If token is invalid or expired
        raise credentials_exception
    
    # Get user from DB
    user = await get_user(db, token_data.username)
    if user is None:
        # User in token not found in DB (e.g., deleted)
        raise credentials_exception
        
    # Return the full user object
    # We can also add checks here (e.g., user.is_active)
    return user