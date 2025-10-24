Codebase-RAG: AI-Powered Codebase Exploration

An intelligent, multi-user, full-stack application designed to "chat" with any public GitHub repository. This tool leverages a sophisticated Retrieval-Augmented Generation (RAG) pipeline to provide fast, context-aware answers to natural language questions about a codebase, significantly reducing onboarding time and accelerating development.

Core Features

Multi-User Authentication: Secure user registration and login system using JWT (JSON Web Tokens).

GitHub Repository Ingestion: Index any public GitHub repository simply by providing its URL.

Persistent, User-Specific Repos: Each user has their own dashboard to manage their list of indexed repositories.

Intelligent AI Chat: Ask complex questions about the code (e.g., "What is the purpose of the useForm hook?", "Where is authentication handled?") and get real-time, accurate answers.

High-Speed RAG Pipeline:

Uses HuggingFace Sentence Transformers for high-quality code chunk embeddings.

Stores vectors in Pinecone for fast, scalable semantic search.

Utilizes Groq's Llama-3 model for ultra-fast and intelligent answer generation.

Multi-Repo Isolation: Employs Pinecone namespaces to ensure chat context never leaks between different repositories.

Tech Stack

Area

Technology

Frontend

Next.js, React, TypeScript, Tailwind CSS, shadcn/ui

Backend

FastAPI, Python 3.11+, Pydantic, Motor (Async MongoDB)

Authentication

JWT (python-jose), Password Hashing (passlib[bcrypt])

Database

MongoDB (for user and repository metadata)

Vector DB

Pinecone

AI / RAG

Groq (Llama-3), LangChain, HuggingFace Sentence Transformers

Architecture Overview

┌───────────────────────┐
│  Frontend (Next.js)   │
│ (localhost:3000)      │
└──────────┬────────────┘
           │ (REST API)
           ▼
┌───────────────────────┐
│  Backend (FastAPI)    │
│ (localhost:8000)      │
└──────────┬────────────┘
           │
     ┌─────┴─────┬────────────┬──────────┐
     ▼           ▼            ▼          ▼
┌───────────┐ ┌──────────┐ ┌────────┐ ┌───────┐
│ MongoDB   │ │ Pinecone │ │ Groq   │ │ Hugging │
│ (Users,   │ │ (Vector  │ │ (LLM)  │ │ Face  │
│ Repos)    │ │ Store)   │ │        │ │ (Embed) │
└───────────┘ └──────────┘ └────────┘ └───────┘


Getting Started

Follow these instructions to get the project running on your local machine.

Prerequisites

Python 3.10+ and pip

Node.js and npm

Git

MongoDB Atlas Account: Get a free connection string.

Pinecone Account: Get a free API key and create an index.

Groq Account: Get a free API key.

1. Backend Setup (codebase-rag-backend)

Clone the repository:

git clone <your-repo-url>


Navigate to the backend directory and create a virtual environment:

cd codebase-rag-backend
python -m venv venv


Activate the environment:

On macOS/Linux: source venv/bin/activate

On Windows: venv\Scripts\activate

Install dependencies:

pip install -r requirements.txt


Create the .env file:
Create a file named .env in the codebase-rag-backend root and add your API keys.

# --- .env ---

# MongoDB
MONGODB_URL="mongodb+srv://<user>:<password>@<cluster>.mongodb.net/?retryWrites=true&w=majority"

# Pinecone
PINECONE_API_KEY="your_pinecone_api_key"
PINECONE_INDEX_NAME="your-pinecone-index-name" # e.g., "codebase-rag"

# Groq
GROQ_API_KEY="your_groq_api_key"

# JWT Authentication
JWT_SECRET_KEY="<your-strong-random-secret-key-e.g.-openssl-rand-hex-32>"
JWT_ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_MINUTES=60


Run the backend server:

uvicorn app.main:app --reload


The server will be running on http://127.0.0.1:8000.

2. Frontend Setup (codebase-rag-frontend)

Open a new terminal. Navigate to the frontend directory:

cd ../codebase-rag-frontend


Install dependencies:

npm install


(Optional) Create .env.local:
By default, the frontend points to http://127.0.0.1:8000. If your backend is elsewhere, create a .env.local file:

# --- .env.local ---
NEXT_PUBLIC_API_URL="[http://127.0.0.1:8000](http://127.0.0.1:8000)"


Run the frontend server:

npm run dev


The application will be available at http://localhost:3000.

API Endpoints

All endpoints (except /register and /token) require a Bearer <token> in the Authorization header.

POST /register: Create a new user.

POST /token: Log in and receive a JWT.

POST /ingest: Ingest a new GitHub repository.

POST /query: Ask a question about an indexed repository.

GET /repositories: Get the current user's list of indexed repositories.

GET /repositories/{repo_id}: Get details for a single repository.

License

This project is licensed under the MIT License. See the LICENSE file for details.