"use client";

import React, { useState } from "react";
import { Github, Send, Loader2, Bot, User, BrainCircuit } from "lucide-react";
import { toast } from "sonner"; // For notifications
import ReactMarkdown from "react-markdown"; // To render markdown
import remarkGfm from "remark-gfm"; // To support GitHub-flavored markdown (tables, etc.)

// Import shadcn/ui components
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";

// --- Constants ---
const BACKEND_API_URL = "http://127.0.0.1:8000";

// --- Types ---
type Message = {
  role: "user" | "assistant";
  content: string;
};

// --- Main Application Component ---
export default function Home() {
  // --- State ---
  const [githubUrl, setGithubUrl] = useState("");
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [isIndexing, setIsIndexing] = useState(false);
  const [isQuerying, setIsQuerying] = useState(false);
  const [namespace, setNamespace] = useState<string | null>(null);

  // --- API Handlers (Phase 5) ---

  const handleIndexRepo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!githubUrl) return;

    setIsIndexing(true);
    setMessages([]); // Clear previous chat
    toast.info("Starting repository indexing...", {
      description: "This may take a few minutes for large repos.",
    });

    try {
      const response = await fetch(`${BACKEND_API_URL}/ingest`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ github_url: githubUrl }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to index repository.");
      }

      const result = await response.json();
      setNamespace(result.namespace);
      setIsIndexing(false);
      toast.success("Repository indexed successfully!", {
        description: `Namespace: ${result.namespace}`,
      });
      setMessages([
        {
          role: "assistant",
          content: `Successfully indexed ${githubUrl}. You can now ask questions about the codebase.`,
        },
      ]);
    } catch (error) {
      console.error(error);
      setIsIndexing(false);
      toast.error("Indexing failed.", {
        description: error instanceof Error ? error.message : "An unknown error occurred.",
      });
    }
  };

  const handleQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query || !namespace) return;

    setIsQuerying(true);
    const userMessage: Message = { role: "user", content: query };
    setMessages((prev) => [...prev, userMessage]);
    setQuery("");

    try {
      const response = await fetch(`${BACKEND_API_URL}/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: userMessage.content, namespace: namespace }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to get an answer.");
      }

      const result = await response.json();
      const botMessage: Message = { role: "assistant", content: result.answer };
      setMessages((prev) => [...prev, botMessage]);
    } catch (error) {
      console.error(error);
      toast.error("Query failed.", {
        description: error instanceof Error ? error.message : "An unknown error occurred.",
      });
      // Optionally remove the user's message if the query fails
      setMessages((prev) => prev.slice(0, -1));
    } finally {
      setIsQuerying(false);
    }
  };

  // --- Render Functions ---

  const renderRepoInput = () => (
    <div className="flex items-center justify-center min-h-screen">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle className="text-2xl flex items-center gap-2">
            <BrainCircuit size={24} /> Codebase RAG
          </CardTitle>
          <CardDescription>
            Enter a public GitHub repository URL to get started.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleIndexRepo} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="github-url">GitHub URL</Label>
              <div className="flex gap-2">
                <Github className="h-10 w-10 text-muted-foreground" />
                <Input
                  id="github-url"
                  placeholder="https://github.com/react-hook-form/react-hook-form"
                  value={githubUrl}
                  onChange={(e) => setGithubUrl(e.target.value)}
                  disabled={isIndexing}
                  required
                />
              </div>
            </div>
            <Button type="submit" className="w-full" disabled={isIndexing}>
              {isIndexing ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                "Index Repository"
              )}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );

  const renderChatInterface = () => (
    <div className="flex flex-col h-screen max-h-screen">
      {/* Header */}
      <header className="p-4 border-b bg-background sticky top-0 z-10">
        <h1 className="text-xl font-semibold flex items-center gap-2">
          <BrainCircuit size={24} /> Querying: {githubUrl.split('/').slice(-2).join('/')}
        </h1>
        <p className="text-sm text-muted-foreground">Namespace: {namespace}</p>
      </header>

      {/* Message List */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.map((msg, index) => (
          <div
            key={index}
            className={`flex items-start gap-3 ${
              msg.role === "user" ? "justify-end" : ""
            }`}
          >
            {msg.role === "assistant" && (
              <div className="p-2 bg-primary rounded-full text-primary-foreground self-start">
                <Bot size={20} />
              </div>
            )}
            <div
              className={`rounded-lg p-3 max-w-[75%] ${
                msg.role === "user"
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted"
              }`}
            >
              {/* Render markdown for bot messages */}
              {msg.role === "assistant" ? (
                <div className="prose prose-sm dark:prose-invert">
                  <ReactMarkdown
                    remarkPlugins={[remarkGfm]}
                    components={{
                      // Style code blocks
                      pre: ({node, ...props}) => <pre className="bg-black/50 p-2 rounded-md" {...props} />,
                      code: ({node, ...props}) => <code className="text-primary-foreground" {...props} />,
                    }}
                  >
                    {msg.content}
                  </ReactMarkdown>
                </div>
              ) : (
                <p className="whitespace-pre-wrap">{msg.content}</p>
              )}
            </div>
            {msg.role === "user" && (
              <div className="p-2 bg-muted rounded-full self-start">
                <User size={20} />
              </div>
            )}
          </div>
        ))}
        {isQuerying && (
           <div className="flex items-start gap-3">
              <div className="p-2 bg-primary rounded-full text-primary-foreground">
                <Bot size={20} />
              </div>
              <div className="rounded-lg p-3 bg-muted flex items-center justify-center">
                 <Loader2 className="h-5 w-5 animate-spin" />
              </div>
           </div>
        )}
      </div>

      {/* Input Form */}
      <footer className="p-4 border-t bg-background sticky bottom-0 z-10">
        <form onSubmit={handleQuery} className="flex gap-2">
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g., What is the main purpose of the `useForm` hook?"
            disabled={isQuerying}
          />
          <Button type="submit" size="icon" disabled={isQuerying || !namespace}>
            <Send size={20} />
          </Button>
        </form>
      </footer>
    </div>
  );

  // --- Main Render ---
  return (
    <main className="min-h-screen bg-background text-foreground">
      {namespace ? renderChatInterface() : renderRepoInput()}
    </main>
  );
}

