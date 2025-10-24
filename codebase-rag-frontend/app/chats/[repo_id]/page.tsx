"use client";

import { useState, useEffect, useRef, FormEvent } from "react";
import { useParams, useRouter } from "next/navigation";
import { useAuth } from "../../context/AuthContext";
import { api } from "@/lib/api";
import ProtectedRoute from "@/components/ProtectedRoute";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { toast } from "sonner";
import { Card, CardContent } from "@/components/ui/card";
import { ArrowLeft, Loader2, Send, User, Bot, Copy, FileCode } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

// Define types
interface RepoDetails {
  _id: string;
  name: string;
  github_url: string;
  namespace: string;
  created_at: string;
}

interface SourceInfo {
  file_path: string;
  score: number;
}

interface Message {
  _id: string;
  role: "user" | "ai";
  content: string;
  created_at: string;
  sources?: SourceInfo[];
}

function ChatPage() {
  const { user, token, loading, logout } = useAuth();
  const router = useRouter();
  const params = useParams();
  const repoId = params.repo_id as string;

  const [repoDetails, setRepoDetails] = useState<RepoDetails | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [query, setQuery] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isPageLoading, setIsPageLoading] = useState(true);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  // --- Effects ---

  // Scroll to bottom when messages change
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // Fetch repo details and message history on load
  useEffect(() => {
    if (repoId && token) {
      const loadChatData = async () => {
        setIsPageLoading(true);
        try {
          console.log("Loading chat data for repo:", repoId);
          
          // Fetch both in parallel
          const [repoData, historyData] = await Promise.all([
            api.getRepoById(repoId),
            api.getMessages(repoId),
          ]);
          
          console.log("Repo data:", repoData);
          console.log("History data:", historyData);
          
          setRepoDetails(repoData);
          setMessages(historyData);
          
          if (historyData.length > 0) {
            toast.success(`Loaded ${historyData.length} previous messages`);
          }
          
        } catch (error: any) {
          console.error("Failed to load chat data:", error);
          toast.error(`Failed to load chat data: ${error.message}`);
          router.push("/"); // Redirect home on error
        } finally {
          setIsPageLoading(false);
        }
      };
      loadChatData();
    }
  }, [repoId, token, router]);

  // --- Handlers ---

  const handleQuerySubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!query.trim() || !repoDetails) return;

    const currentQuery = query.trim();
    setQuery(""); // Clear input immediately
    setIsLoading(true);

    // Create optimistic user message
    const optimisticUserMessage: Message = {
      _id: "temp-user-" + Date.now(),
      role: "user",
      content: currentQuery,
      created_at: new Date().toISOString(),
    };

    // Add user message to state immediately
    setMessages((prev) => [...prev, optimisticUserMessage]);

    try {
      // Backend handles saving both user and AI messages
      const response = await api.queryRepo(
        currentQuery,
        repoDetails.namespace,
        repoDetails._id
      );

      console.log("Query response:", response);

      // Create AI message with sources
      const aiMessage: Message = {
        _id: "temp-ai-" + Date.now(),
        role: "ai",
        content: response.answer,
        sources: response.sources || [],
        created_at: new Date().toISOString(),
      };
      
      // Replace optimistic message with actual message and add AI response
      setMessages((prev) => {
        // Remove the optimistic message and add both messages from backend
        const filtered = prev.filter((m) => m._id !== optimisticUserMessage._id);
        return [...filtered, optimisticUserMessage, aiMessage];
      });

      // Show success toast with source count
      if (response.sources && response.sources.length > 0) {
        toast.success(`Answer generated using ${response.sources.length} source file(s)`);
      } else {
        toast.success("Answer generated");
      }

    } catch (error: any) {
      console.error("Query failed:", error);
      toast.error(`Query failed: ${error.message || "Unknown error"}`);
      
      // Remove the optimistic user message on failure
      setMessages((prev) => prev.filter((m) => m._id !== optimisticUserMessage._id));
    } finally {
      setIsLoading(false);
    }
  };

  const handleCopy = (content: string) => {
    navigator.clipboard.writeText(content);
    toast.success("Copied to clipboard!");
  };

  // Format date helper
  const formatMessageTime = (dateString: string) => {
    const date = new Date(dateString);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);

    if (diffMins < 1) return "Just now";
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays < 7) return `${diffDays}d ago`;
    
    return date.toLocaleDateString();
  };

  // --- Render ---

  if (isPageLoading) {
    return (
      <div className="flex h-screen w-full items-center justify-center">
        <div className="text-center space-y-4">
          <Loader2 className="h-12 w-12 animate-spin mx-auto" />
          <p className="text-sm text-muted-foreground">Loading chat history...</p>
        </div>
      </div>
    );
  }

  if (!repoDetails) {
    return (
      <div className="flex h-screen w-full items-center justify-center">
        <div className="text-center space-y-4">
          <p className="text-lg font-semibold">Repository not found</p>
          <Button onClick={() => router.push("/")}>Go back home</Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen flex-col">
      {/* Header */}
      <header className="flex items-center space-x-4 border-b p-4 bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
        <Button variant="outline" size="icon" onClick={() => router.push("/")}>
          <ArrowLeft className="h-4 w-4" />
        </Button>
        <div className="flex-1">
          <h1 className="text-xl font-bold">{repoDetails.name}</h1>
          <a
            href={repoDetails.github_url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-sm text-muted-foreground hover:underline"
          >
            {repoDetails.github_url}
          </a>
        </div>
        {messages.length > 0 && (
          <div className="text-sm text-muted-foreground">
            {messages.length} messages
          </div>
        )}
      </header>

      {/* Chat Area */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 && !isLoading && (
          <div className="flex flex-col items-center justify-center h-full text-center space-y-4">
            <Bot className="h-16 w-16 text-muted-foreground/50" />
            <div className="space-y-2">
              <h2 className="text-2xl font-semibold">Start a conversation</h2>
              <p className="text-muted-foreground max-w-md">
                Ask questions about the codebase and I&apos;ll help you understand it better.
              </p>
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <div
            key={msg._id}
            className={`flex items-start space-x-3 ${
              msg.role === "user" ? "justify-end" : ""
            }`}
          >
            {msg.role === "ai" && (
              <span className="flex-shrink-0 rounded-full bg-primary p-2 text-primary-foreground">
                <Bot className="h-5 w-5" />
              </span>
            )}
            <div className="flex flex-col space-y-2 max-w-xs md:max-w-md lg:max-w-2xl">
              <Card
                className={`${
                  msg.role === "user"
                    ? "bg-primary text-primary-foreground"
                    : "bg-secondary"
                }`}
              >
                <CardContent className="p-3">
                  <div className="prose prose-sm dark:prose-invert max-w-none">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {msg.content}
                    </ReactMarkdown>
                  </div>
                  <div className="flex items-center justify-between mt-2 pt-2 border-t border-border/50">
                    <span className="text-[10px] opacity-60">
                      {formatMessageTime(msg.created_at)}
                    </span>
                    {msg.role === "ai" && (
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-6 w-6"
                        onClick={() => handleCopy(msg.content)}
                      >
                        <Copy className="h-3 w-3" />
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
              
              {/* Display sources for AI messages */}
              {msg.role === "ai" && msg.sources && msg.sources.length > 0 && (
                <Card className="bg-muted/50">
                  <CardContent className="p-2">
                    <div className="flex items-center space-x-1 text-xs text-muted-foreground mb-1">
                      <FileCode className="h-3 w-3" />
                      <span className="font-medium">Sources ({msg.sources.length}):</span>
                    </div>
                    <div className="space-y-1">
                      {msg.sources.map((source, idx) => (
                        <div 
                          key={idx} 
                          className="text-xs text-muted-foreground flex items-center justify-between gap-2"
                        >
                          <span className="truncate flex-1 font-mono" title={source.file_path}>
                            {source.file_path.split('/').pop() || source.file_path}
                          </span>
                          <span className="ml-2 font-mono text-[10px] bg-background/50 px-1 rounded">
                            {(source.score * 100).toFixed(0)}%
                          </span>
                        </div>
                      ))}
                    </div>
                  </CardContent>
                </Card>
              )}
            </div>
            
            {msg.role === "user" && (
              <span className="flex-shrink-0 rounded-full bg-secondary p-2 text-secondary-foreground">
                <User className="h-5 w-5" />
              </span>
            )}
          </div>
        ))}
        
        {isLoading && (
          <div className="flex items-start space-x-3">
            <span className="flex-shrink-0 rounded-full bg-primary p-2 text-primary-foreground">
              <Bot className="h-5 w-5" />
            </span>
            <Card className="max-w-xs bg-secondary">
              <CardContent className="p-3">
                <div className="flex items-center space-x-2">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span className="text-sm text-muted-foreground">Thinking...</span>
                </div>
              </CardContent>
            </Card>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Form */}
      <footer className="border-t p-4 bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
        <form onSubmit={handleQuerySubmit} className="flex space-x-2">
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask a question about the codebase..."
            disabled={isLoading}
            className="flex-1"
          />
          <Button type="submit" disabled={isLoading || !query.trim()}>
            {isLoading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Send className="h-4 w-4" />
            )}
          </Button>
        </form>
      </footer>
    </div>
  );
}

// Wrap the page with the ProtectedRoute component
export default function ProtectedChatPage() {
  return (
    <ProtectedRoute>
      <ChatPage />
    </ProtectedRoute>
  );
}