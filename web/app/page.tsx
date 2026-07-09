"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  FileText,
  Plus,
  ArrowRight,
  Clock,
  CheckCircle2,
  AlertTriangle,
  Trash2,
  Loader2,
} from "lucide-react";

type Run = {
  id: string;
  doc_name: string;
  run_dir: string;
  timestamp: number;
};

export default function Dashboard() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    async function fetchRuns() {
      try {
        const res = await fetch("/api/runs");
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Failed to load past runs");
        setRuns(data.runs || []);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Error loading runs");
      } finally {
        setLoading(false);
      }
    }
    fetchRuns();
  }, []);

  const [isFormatting, setIsFormatting] = useState(false);

  async function formatDatabase() {
    if (!window.confirm("Are you sure you want to delete all verified analysis reports? This action cannot be undone.")) {
      return;
    }
    
    setIsFormatting(true);
    setError("");
    
    try {
      const res = await fetch("/api/runs", { method: "DELETE" });
      const data = await res.json();
      
      if (!res.ok) throw new Error(data.error || "Failed to format database");
      
      setRuns([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error formatting database");
    } finally {
      setIsFormatting(false);
    }
  }

  return (
    <main className="min-h-[calc(100vh-56px)] p-6 lg:p-10 font-sans text-ink">
      <div className="mx-auto max-w-6xl">
        {/* Page Header */}
        <header className="mb-8 flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4 animate-rise">
          <div className="flex items-start gap-4">
            <div className="section-icon mt-1">
              <CheckCircle2 className="h-5 w-5" />
            </div>
            <div>
              <h1 className="font-display text-3xl text-ink">Verified Analysis Registry</h1>
              <p className="mt-1 text-sm text-muted">
                Central database of multi-agent processed and verified tender analysis reports.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <button
              className="btn-danger"
              onClick={formatDatabase}
              disabled={isFormatting}
            >
              {isFormatting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Trash2 className="h-4 w-4" />
              )}
              {isFormatting ? "Formatting..." : "Format Database"}
            </button>
            <Link href="/tenders/new" className="btn-primary">
              <Plus className="h-4 w-4" />
              Ingest New Document
            </Link>
          </div>
        </header>

        {/* Error Banner */}
        {error && (
          <div className="mb-6 flex items-center gap-3 rounded-xl border border-danger-border bg-danger-light p-4 text-sm text-danger animate-fade-in">
            <AlertTriangle className="h-5 w-5 shrink-0" />
            {error}
          </div>
        )}

        {/* Content Area */}
        <section className="animate-rise" style={{ animationDelay: "100ms" }}>
          {loading ? (
            <div className="panel p-8">
              <div className="flex flex-col items-center justify-center py-12">
                <Loader2 className="h-8 w-8 animate-spin text-accent mb-4" />
                <p className="text-sm text-muted">Loading analysis registry...</p>
              </div>
            </div>
          ) : runs.length === 0 ? (
            <div className="panel p-8">
              <div className="empty-state">
                <div className="empty-state-icon">
                  <AlertTriangle className="h-7 w-7" />
                </div>
                <h3 className="font-display text-xl text-ink mb-2">Registry is Empty</h3>
                <p className="text-sm text-muted max-w-sm">
                  No verified analyses in the repository. Navigate to the ingestion portal to
                  process a tender document.
                </p>
                <Link href="/tenders/new" className="btn-primary mt-6">
                  <Plus className="h-4 w-4" />
                  Ingest New Document
                </Link>
              </div>
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {runs.map((run, idx) => (
                <Link
                  key={run.id}
                  href={`/tenders/${run.id}`}
                  className="panel-hover group relative flex flex-col justify-between p-5 animate-rise"
                  style={{ animationDelay: `${idx * 60}ms` }}
                >
                  <div>
                    <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-xl bg-accent/10 text-accent transition-colors group-hover:bg-accent group-hover:text-white">
                      <FileText className="h-5 w-5" />
                    </div>
                    <h3 className="font-semibold text-ink line-clamp-2 group-hover:text-accent transition-colors">
                      {run.doc_name}
                    </h3>
                  </div>
                  <div className="mt-6 flex items-center justify-between text-xs text-muted">
                    <span className="flex items-center gap-1.5">
                      <Clock className="h-3.5 w-3.5" />
                      {new Date(run.timestamp).toLocaleDateString("en-US", {
                        year: "numeric",
                        month: "short",
                        day: "numeric",
                      })}
                    </span>
                    <span className="flex items-center gap-1 font-semibold text-accent opacity-0 translate-x-1 transition-all group-hover:opacity-100 group-hover:translate-x-0">
                      View Report
                      <ArrowRight className="h-3.5 w-3.5" />
                    </span>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
