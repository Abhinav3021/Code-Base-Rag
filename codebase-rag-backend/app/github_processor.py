import git
import os
import shutil
from typing import List, Dict, Optional

# Supported file extensions for code extraction
SUPPORTED_FILE_EXTENSIONS = {
    '.py', '.js', '.ts', '.tsx', '.jsx', '.go', '.java', '.c', '.cpp', '.h', '.hpp',
    '.rb', '.php', '.swift', '.kt', '.rs', '.scala', '.m', '.sh',
    '.md', '.txt', '.json', '.yml', '.yaml', '.toml', '.ini',
}

# --- File Processors ---

def read_file_content(file_path: str) -> Optional[str]:
    """Tries to read a file's content as a UTF-8 string."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except UnicodeDecodeError:
        print(f"Warning: Skipping file {file_path}, not UTF-8 decodable.")
    except Exception as e:
        print(f"Error reading file {file_path}: {e}")
    return None

def process_repository(repo_path: str) -> Dict[str, str]:
    """
    Walks through the cloned repo and extracts content from supported files.
    
    Args:
        repo_path: The local file path to the cloned repository.

    Returns:
        A dictionary mapping the file's relative path to its text content.
    """
    file_contents = {}
    print(f"Processing repository at {repo_path}...")
    
    for root, _, files in os.walk(repo_path):
        # Skip .git directory
        if '.git' in root.split(os.sep):
            continue
            
        for file in files:
            _, ext = os.path.splitext(file)
            if ext in SUPPORTED_FILE_EXTENSIONS:
                file_path = os.path.join(root, file)
                content = read_file_content(file_path)
                if content:
                    # Create a relative path to use as a key (e.g., "src/main.py")
                    relative_path = os.path.relpath(file_path, repo_path)
                    # Use forward slashes for cross-platform consistency
                    file_contents[relative_path.replace(os.sep, '/')] = content
                    
    print(f"Processed {len(file_contents)} supported files.")
    return file_contents

# --- Main Function ---

def clone_and_process_repo(github_url: str) -> Dict[str, str]:
    """
    Clones a public GitHub repository and processes its files.
    
    Args:
        github_url: The URL of the GitHub repository.

    Returns:
        A dictionary mapping relative file paths to their content.
    """
    temp_dir = None
    try:
        # Create a temporary directory to clone the repo
        # Using a more robust temp directory name
        temp_dir = os.path.join(os.getcwd(), f"temp_repo_{uuid.uuid4().hex[:8]}")
        
        # Clean up old directory if it somehow exists (unlikely)
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
            
        print(f"Cloning {github_url} into {temp_dir}...")
        # Clone the repository
        git.Repo.clone_from(github_url, temp_dir, depth=1) # Shallow clone for speed
        
        # Process the files in the cloned directory
        file_contents = process_repository(temp_dir)
        
        return file_contents
        
    except git.GitCommandError as e:
        print(f"Git clone error: {e}")
        raise ValueError(f"Failed to clone repository. Check URL or repository permissions: {e}")
    except Exception as e:
        print(f"An error occurred in clone_and_process_repo: {e}")
        raise
    finally:
        # Always clean up the temporary directory
        if temp_dir and os.path.exists(temp_dir):
            try:
                shutil.rmtree(temp_dir)
                print(f"Cleaned up temporary directory: {temp_dir}")
            except Exception as e:
                print(f"Error cleaning up directory {temp_dir}: {e}")

# We need uuid for the temp directory
import uuid
