import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from typing import Dict, List, Any

# --- Global Variables ---
llm = None

# --- RAG Prompt Template ---
RAG_PROMPT_TEMPLATE = """
You are an expert software engineer and code assistant.
A user is asking a question about a codebase.
Use the following retrieved code snippets (Context) to answer their question.
If the context doesn't contain the answer, state that you couldn't find the answer in the provided code.
Do not make up information. Be concise and precise.

Context:
{context}

Question:
{question}

Answer:
"""

# --- RAG Pipeline Initialization ---

def init_rag_pipeline():
    """
    Initializes the Groq LLM.
    This is called once at startup by main.py's lifespan.
    """
    global llm
    load_dotenv()
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY must be set in .env")

    try:
        # Initialize the LLM - try these model names in order
        llm = ChatGroq(
            temperature=0,
            model_name="openai/gpt-oss-20b",  # Updated model name
            api_key=GROQ_API_KEY
        )
        print("✓ Groq LLM (Llama-3) initialized successfully.")
    except Exception as e:
        print(f"✗ Failed to initialize Groq LLM: {e}")
        raise

# --- Main Query Function ---

def query_rag_pipeline(query: str, namespace: str, top_k: int = 5) -> Dict[str, Any]:
    """
    Performs the full RAG query.
    """
    from .vector_processor import get_query_embedding, index
    
    if llm is None:
        raise RuntimeError("RAG pipeline not initialized. Call init_rag_pipeline() first.")
    
    if index is None:
        raise RuntimeError("Pinecone index not initialized. Check vector_processor setup.")

    try:
        # 1. Embed the query
        print(f"Embedding user query: '{query[:50]}...'")
        query_embedding = get_query_embedding(query)
        
        if not query_embedding:
            raise ValueError("Failed to generate query embedding")

        # 2. Retrieve context from Pinecone
        print(f"Querying Pinecone index in namespace '{namespace}'...")
        query_response = index.query(
            namespace=namespace,
            vector=query_embedding,
            top_k=top_k,
            include_metadata=True
        )
        
        # 3. Format the context for the prompt
        context_parts = []
        sources = []  # This will be List[Dict[str, Any]]
        seen_files = set()  # Track unique files
        
        matches = query_response.get('matches', [])
        print(f"Found {len(matches)} relevant code chunks.")
        
        for match in matches:
            metadata = match.get('metadata', {})
            file_path = metadata.get('file_path', 'unknown_file')
            text_chunk = metadata.get('text_chunk', '')
            score = match.get('score', 0.0)
            
            if text_chunk:
                context_parts.append(
                    f"--- Start of {file_path} (relevance: {score:.2f}) ---\n"
                    f"{text_chunk}\n"
                    f"--- End of {file_path} ---"
                )
                
                # Add to sources only once per file
                if file_path not in seen_files:
                    sources.append({
                        'file_path': file_path,
                        'score': float(score)
                    })
                    seen_files.add(file_path)

        if not context_parts:
            print("No relevant context found in Pinecone.")
            return {
                "answer": "I couldn't find any relevant code snippets in the indexed repository to answer your question.",
                "sources": []  # Empty list
            }

        context = "\n\n".join(context_parts)

        # 4. Generate answer
        print("Generating answer with Groq LLM...")
        
        prompt_template = ChatPromptTemplate.from_template(RAG_PROMPT_TEMPLATE)
        
        chain = (
            {
                "context": lambda x: x["context"],
                "question": lambda x: x["question"]
            }
            | prompt_template
            | llm
            | StrOutputParser()
        )
        
        answer = chain.invoke({
            "context": context,
            "question": query
        })

        print("✓ Answer generated successfully.")
        print(f"Returning sources: {sources}")  # DEBUG LINE
        
        # IMPORTANT: Return as dict with proper structure
        return {
            "answer": str(answer).strip(),
            "sources": sources  # List[Dict[str, Any]]
        }

    except Exception as e:
        print(f"✗ Error in RAG pipeline: {e}")
        import traceback
        traceback.print_exc()
        raise RuntimeError(f"RAG pipeline error: {str(e)}")
