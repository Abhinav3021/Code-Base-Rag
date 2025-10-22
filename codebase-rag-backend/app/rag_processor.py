import os
from dotenv import load_dotenv
from pinecone import Pinecone
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers.string import StrOutputParser


# Import the embedding model from vector_processor
# This is crucial so we use the *exact same model* for querying as we did for embedding
from .vector_processor import model, PINECONE_INDEX_NAME

# --- Load Environment Variables ---
load_dotenv()

# --- Initialize Clients ---
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")

if not GROQ_API_KEY:
    raise ValueError("Groq API key must be set in the .env file.")
if not PINECONE_API_KEY:
    raise ValueError("Pinecone API key must be set in the .env file.")

# Initialize Pinecone
pc = Pinecone(api_key=PINECONE_API_KEY)
index = pc.Index(PINECONE_INDEX_NAME)

# Initialize Groq Chat Model
# We use Llama-3 70b for high-quality, fast responses.
chat_model = ChatGroq(
    model="openai/gpt-oss-20b",
    groq_api_key=GROQ_API_KEY
)

# --- RAG Prompt Template ---
# This template instructs the LLM how to behave.
# It's designed to answer questions about a codebase, using the provided context.
SYSTEM_PROMPT = """
You are a senior software engineer and an expert in the codebase.
You will be given a user's question and a set of relevant code snippets from the repository.
Your task is to answer the user's question based *only* on the provided code snippets.

Instructions:
1.  Answer the question accurately and concisely.
2.  If the provided context contains the answer, synthesize it.
3.  If the context does *not* contain enough information to answer the question, state that clearly. Do not make up information or code.
4.  You can include code snippets in your answer if it's helpful. Use markdown formatting for code blocks.
5.  Be friendly and helpful.

Here is the context (relevant code snippets):
---
{context}
---
"""

# --- RAG Chain ---

def get_retrieved_context(query: str, namespace: str, top_k: int = 5) -> str:
    """
    Retrieves the most relevant context from Pinecone.
    """
    print(f"Retrieving context for query: '{query}' in namespace: '{namespace}'")
    
    # 1. Embed the user's query
    query_embedding = model.encode(query).tolist()
    
    # 2. Query Pinecone
    query_response = index.query(
        namespace=namespace,
        vector=query_embedding,
        top_k=top_k, # Get the top 5 most relevant chunks
        include_metadata=True
    )
    
    # 3. Format the context for the LLM
    context_snippets = []
    if query_response['matches']:
        for match in query_response['matches']:
            metadata = match['metadata']
            snippet = f"--- From file: {metadata['file_path']} ---\n{metadata['text']}\n--- End of file snippet ---"
            context_snippets.append(snippet)
    
    return "\n\n".join(context_snippets)

def generate_answer_from_context(query: str, context: str) -> str:
    """
    Generates an answer using Groq's LLM based on the query and context.
    """
    print("Generating answer from context...")
    
    # Create the prompt using LangChain templates
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("human", "{query}")
    ])
    
    # Create the RAG "chain"
    # This chain will:
    # 1. Take the `query` and `context`
    # 2. Format them into the prompt
    # 3. Send the prompt to the Groq model
    # 4. Parse the output into a simple string
    rag_chain = prompt | chat_model | StrOutputParser()
    
    # Invoke the chain
    answer = rag_chain.invoke({
        "context": context,
        "query": query
    })
    
    return answer

def query_rag(query: str, namespace: str) -> dict:
    """
    Orchestrates the entire RAG process.
    """
    # 1. Retrieval
    context = get_retrieved_context(query, namespace)
    
    if not context:
        print("No relevant context found in the vector store.")
        return {
            "answer": "I'm sorry, but I couldn't find any relevant code snippets in this repository to answer your question.",
            "context": []
        }
        
    # 2. Generation
    answer = generate_answer_from_context(query, context)
    
    return {
        "answer": answer,
        "context_used": context
    }
