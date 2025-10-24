"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "./context/AuthContext";
import { api } from "@/lib/api";
import ProtectedRoute from "@/components/ProtectedRoute";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { toast } from "sonner";
import { Loader2, Plus, Github, LogOut, ArrowRight, BrainCircuit } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";

// Define the shape of a repository
interface Repository {
  _id: string;
  github_url: string;
  namespace: string;
  repo_id: string;
}

export default function DashboardPage() {
  // We wrap the main content in ProtectedRoute
  return (
    <ProtectedRoute>
      <Dashboard />
    </ProtectedRoute>
  );
}

function Dashboard() {
  const { user, logout } = useAuth();
  const router = useRouter();

  const [githubUrl, setGithubUrl] = useState("");
  const [isIndexing, setIsIndexing] = useState(false);
  const [isLoadingRepos, setIsLoadingRepos] = useState(true);
  const [repositories, setRepositories] = useState<Repository[]>([]);

  // Fetch user's repositories on load
  useEffect(() => {
    fetchRepositories();
  }, []);

  const fetchRepositories = async () => {
    setIsLoadingRepos(true);
    try {
      const data: Repository[] = await api.get("/repositories");
      setRepositories(data);
    } catch (error: any) {
      toast.error(`Failed to fetch repositories: ${error.message}`);
    } finally {
      setIsLoadingRepos(false);
    }
  };

  const handleIndexRepository = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!githubUrl) {
      toast.error("Please enter a GitHub URL.");
      return;
    }

    // Basic URL validation
    if (!githubUrl.startsWith("https://github.com/")) {
      toast.error("Invalid GitHub URL. Must start with https://github.com/");
      return;
    }

    setIsIndexing(true);
    const toastId = toast.loading("Starting repository ingestion...", {
      description: "This may take several minutes for large repos. Please wait.",
    });

    try {
      const response = await api.post("/ingest", { github_url: githubUrl });
      toast.success("Repository indexed successfully!", {
        id: toastId,
        description: `Namespace: ${response.namespace}`,
      });
      setGithubUrl(""); // Clear input
      fetchRepositories(); // Refresh the list
      
      // Automatically navigate to the new chat
      router.push(`/chats/${response.repository_id}`);
      
    } catch (error: any) {
      toast.error(`Indexing failed: ${error.message}`, { id: toastId });
    } finally {
      setIsIndexing(false);
    }
  };

  return (
    <div className="flex min-h-screen w-full flex-col bg-background">
      <header className="sticky top-0 z-10 flex h-16 items-center justify-between border-b bg-background/95 px-4 backdrop-blur md:px-6">
        <Link href="/" className="flex items-center gap-2 font-semibold">
          <BrainCircuit className="h-6 w-6 text-primary" />
          <span>Codebase RAG</span>
        </Link>
        <div className="flex items-center gap-2">
          <span className="text-sm text-muted-foreground hidden sm:inline">
            {user?.sub}
          </span>
          <Button variant="outline" size="icon" onClick={logout}>
            <LogOut className="h-4 w-4" />
          </Button>
        </div>
      </header>
      
      <main className="flex-1 p-4 md:p-8 lg:p-12">
        <div className="max-w-4xl mx-auto space-y-8">
          {/* Index New Repo Card */}
          <Card>
            <CardHeader>
              <CardTitle>Index a New Repository</CardTitle>
              <CardDescription>
                Enter a public GitHub repository URL to index its contents.
              </CardDescription>
            </CardHeader>
            <form onSubmit={handleIndexRepository}>
              <CardContent>
                <div className="flex flex-col sm:flex-row sm:items-end gap-2">
                  <div className="flex-1 space-y-2">
                    <Label htmlFor="github-url">GitHub URL</Label>
                    <div className="relative">
                      <Github className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                      <Input
                        id="github-url"
                        placeholder="https://github.com/user/repo"
                        value={githubUrl}
                        onChange={(e) => setGithubUrl(e.target.value)}
                        disabled={isIndexing}
                        className="pl-8"
                      />
                    </div>
                  </div>
                  <Button type="submit" disabled={isIndexing} className="sm:w-auto w-full">
                    {isIndexing ? (
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    ) : (
                      <Plus className="mr-2 h-4 w-4" />
                    )}
                    Index Repository
                  </Button>
                </div>
              </CardContent>
            </form>
          </Card>

          {/* Indexed Repositories List */}
          <Card>
            <CardHeader>
              <CardTitle>Your Indexed Repositories</CardTitle>
              <CardDescription>
                Select a repository to start chatting with it.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {isLoadingRepos ? (
                <div className="space-y-4">
                  <Skeleton className="h-10 w-full" />
                  <Skeleton className="h-10 w-full" />
                </div>
              ) : repositories.length === 0 ? (
                <p className="text-center text-muted-foreground">
                  You haven `&apos` t indexed any repositories yet.
                </p>
              ) : (
                <div className="space-y-2">
                  {repositories.map((repo) => (
                    <Link href={`/chats/${repo._id}`} key={repo._id} passHref>
                      <Button
                        variant="outline"
                        className="w-full justify-between h-auto"
                      >
                        <span className="text-left break-all p-2">
                          {repo.github_url.replace("https://github.com/", "")}
                        </span>
                        <ArrowRight className="h-4 w-4 ml-4 flex-shrink-0" />
                      </Button>
                    </Link>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}

