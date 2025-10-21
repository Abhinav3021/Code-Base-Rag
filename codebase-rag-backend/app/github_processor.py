import os
import shutil
import stat
import tempfile
from typing import List, Set
import git
from .models import FileContent

# --- Configuration ---
# Define the file extensions that the application will process.
SUPPORTED_EXTENSIONS = {
    '.py', '.js', '.ts', '.tsx', '.jsx', '.java', '.go', '.rs', '.c', '.cpp', '.h', '.hpp',
    '.md', '.html', '.css', '.scss', '.sh', '.yml', '.yaml', '.json', '.toml', '.rb'
}

def handle_remove_readonly(func, path, exc):
    """
    Error handler for shutil.rmtree.

    If the error is due to a read-only file, it changes the file's permissions
    and tries to delete it again. Otherwise, it re-raises the error.
    """
    excvalue = exc[1]
    if func in (os.rmdir, os.remove, os.unlink) and excvalue.errno == 13: # EACCES
        os.chmod(path, stat.S_IRWXU | stat.S_IRWXG | stat.S_IRWXO)  # 0777
        func(path)
    else:
        raise

def process_repository_files(repo_path: str) -> List[FileContent]:
    """
    Walks through a local repository path and extracts content from supported files.

    Args:
        repo_path: The local path to the cloned repository.

    Returns:
        A list of FileContent objects.
    """
    processed_files: List[FileContent] = []
    for root, _, files in os.walk(repo_path):
        if '.git' in root:
            continue
        
        for file in files:
            file_path = os.path.join(root, file)
            _, extension = os.path.splitext(file_path)
            
            if extension in SUPPORTED_EXTENSIONS:
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                        relative_path = os.path.relpath(file_path, repo_path)
                        processed_files.append(FileContent(file_path=relative_path, content=content))
                except Exception as e:
                    print(f"Could not read file {file_path}: {e}")
    
    return processed_files
