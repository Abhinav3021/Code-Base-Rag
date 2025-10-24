// lib/api.ts
import { AuthContextType } from "../app/context/AuthContext";

// Define the API base URL
const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

interface SourceInfo {
  file_path: string;
  score: number;
}

interface QueryResponse {
  answer: string;
  sources: SourceInfo[];
}

interface Message {
  _id: string;
  role: "user" | "ai";
  content: string;
  created_at: string;
}

interface RepoDetails {
  _id: string;
  name: string;
  github_url: string;
  namespace: string;
  created_at: string;
}


// Type definition for our API error structure
export interface ApiError {
  detail: string | { msg: string; loc: any[] }[];
}

/**
 * A utility function to get the auth token from localStorage.
 * This is safer than passing the auth context around everywhere.
 */
const getToken = (): string | null => {
  if (typeof window === "undefined") {
    return null;
  }
  return localStorage.getItem("token");
};

/**
 * The core API fetch function.
 * Manages headers, token, and error handling.
 */
const apiFetch = async (
  endpoint: string,
  options: RequestInit = {}
): Promise<any> => {
  const token = getToken();
  const headers = new Headers(options.headers || {});
  headers.set("Content-Type", "application/json");

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const config: RequestInit = {
    ...options,
    headers,
  };

  try {
    const response = await fetch(`${API_URL}${endpoint}`, config);

    if (!response.ok) {
      // Try to parse the error response from the backend
      let errorData: ApiError;
      try {
        errorData = await response.json();
      } catch (jsonError) {
        // Not a JSON response, use status text
        throw new Error(response.statusText);
      }
      
      // Log the specific error detail
      console.error("API Error Detail:", errorData.detail);

      // Create a user-friendly error message
      let errorMessage: string;
      if (typeof errorData.detail === "string") {
        errorMessage = errorData.detail;
      } else if (Array.isArray(errorData.detail)) {
        // Handle Pydantic validation errors
        errorMessage = errorData.detail
          .map((err) => `${err.loc.join(".")}: ${err.msg}`)
          .join(", ");
      } else {
        errorMessage = "An unknown error occurred.";
      }

      throw new Error(errorMessage);
    }

    // Handle 204 No Content
    if (response.status === 204) {
      return null;
    }

    // Parse successful JSON response
    return await response.json();
  } catch (error) {
    console.error("API fetch error:", error);
    // Re-throw the structured error message
    throw error;
  }
};

// Export pre-configured request methods
export const api = {
  get: (endpoint: string) => apiFetch(endpoint, { method: "GET" }),
  
  post: (endpoint: string, body: any) =>
    apiFetch(endpoint, {
      method: "POST",
      body: JSON.stringify(body),
    }),
    
  put: (endpoint: string, body: any) =>
    apiFetch(endpoint, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
    
  delete: (endpoint: string) => apiFetch(endpoint, { method: "DELETE" }),

  // Specific helper for form-data (like /token)
  postForm: (endpoint: string, body: URLSearchParams) => {
    const token = getToken();
    const headers = new Headers();
    headers.set("Content-Type", "application/x-www-form-urlencoded");

    // Note: We don't add Authorization header for the /token endpoint
    // but this function could be reused for other form posts if needed.

    return apiFetch(endpoint, {
      method: "POST",
      headers,
      body,
    });
  },

  // --- App-Specific API Functions ---

  // Auth (Phase 6)
  login: (formData: URLSearchParams) => 
    api.postForm("/token", formData),
    
  register: (data: any) => 
    api.post("/register", data),
    
  getMe: () => 
    api.get("/users/me"),

  // Repositories (Phase 7)
  ingestRepo: (github_url: string) =>
    api.post("/ingest", { github_url }),

  getRepos: () =>
    api.get("/repositories"),

  // getRepoById: (repoId: string) =>
  //   api.get(`/repositories/${repoId}`),

  // // Query (Phase 8)
  // queryRepo: (query: string, namespace: string, repo_id: string) =>
  //   api.post("/query", { query, namespace, repo_id }),

  // // Chat History (Phase 8)
  // getMessages: (repoId: string) =>
  //   api.get(`/repositories/${repoId}/messages`),

  getRepoById: async (repoId: string): Promise<RepoDetails> => {
    const response = await fetch(`${API_URL}/repositories/${repoId}`, {
      headers: {
        Authorization: `Bearer ${getToken()}`,
      },
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || "Failed to fetch repository");
    }

    return response.json();
  },

  // Get messages for a repository
  getMessages: async (repoId: string): Promise<Message[]> => {
    const response = await fetch(`${API_URL}/repositories/${repoId}/messages`, {
      headers: {
        Authorization: `Bearer ${getToken()}`,
      },
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || "Failed to fetch messages");
    }

    return response.json();
  },

  // Query repository
  queryRepo: async (
    query: string,
    namespace: string,
    repoId: string
  ): Promise<QueryResponse> => {
    const response = await fetch(`${API_URL}/query`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${getToken()}`,
      },
      body: JSON.stringify({ query, namespace, repo_id: repoId }),
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || "Query failed");
    }

    return response.json();
  },
};

