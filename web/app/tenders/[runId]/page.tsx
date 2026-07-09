"use client";

import { useEffect, useState, useRef } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  Download,
  FileText,
  Loader2,
  MessageSquare,
  Send,
  ChevronDown,
  X,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

type ChatMsg = { role: "user" | "assistant"; content: string };
type MemoryState = {
  running_summary: string;
  recent_turns: Array<{ role: string; content: string }>;
  total_turns: number;
};

export default function TenderPage({ params }: { params: { runId: string } }) {
  const { runId } = params;

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [runData, setRunData] = useState<any>(null);

  const [previewContent, setPreviewContent] = useState<string>("");
  const [previewFile, setPreviewFile] = useState<string>("");
  const [availableFiles, setAvailableFiles] = useState<Array<{ relative: string; name: string }>>([]);

  const [chat, setChat] = useState<ChatMsg[]>([]);
  const [memory, setMemory] = useState<MemoryState>({
    running_summary: "",
    recent_turns: [],
    total_turns: 0,
  });
  const [question, setQuestion] = useState("");
  const [isChatting, setIsChatting] = useState(false);
  const [isChatOpen, setIsChatOpen] = useState(false);

  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chat, isChatting]);

  useEffect(() => {
    async function loadRun() {
      try {
        const res = await fetch("/api/runs");
        const data = await res.json();
        if (!res.ok) throw new Error(data.error);

        const run = data.runs.find((r: any) => r.id === runId);
        if (!run) throw new Error("Run not found");

        setRunData(run);
        setAvailableFiles(run.files || []);

        const targetFile =
          run.files?.find((f: any) => f.relative === "selected_analysis_report.md")?.relative ||
          run.files?.find((f: any) => f.relative === "extraction_report.md")?.relative ||
          run.files?.[0]?.relative ||
          "";

        setPreviewFile(targetFile);

        if (targetFile) {
          const q = new URLSearchParams({ runDir: run.run_dir, path: targetFile }).toString();
          const fileRes = await fetch(`/api/files?${q}`);
          const fileData = await fileRes.json();
          if (!fileRes.ok) throw new Error(fileData?.error || "Failed loading preview");
          setPreviewContent(fileData.content);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Error loading tender analysis");
      } finally {
        setLoading(false);
      }
    }
    loadRun();
  }, [runId]);

  async function loadFile(relative: string) {
    if (!runData || relative === previewFile) return;
    setPreviewFile(relative);
    setPreviewContent("");

    try {
      const q = new URLSearchParams({ runDir: runData.run_dir, path: relative }).toString();
      const fileRes = await fetch(`/api/files?${q}`);
      const fileData = await fileRes.json();
      if (!fileRes.ok) throw new Error(fileData?.error || "Failed loading file");
      setPreviewContent(fileData.content);
    } catch (err) {
      setPreviewContent("Error loading file content.");
    }
  }

  async function onSendChat() {
    if (!question.trim() || !runData) return;
    setError("");

    const currentMsg = question.trim();
    setQuestion("");

    const newMsgs: ChatMsg[] = [...chat, { role: "user", content: currentMsg }];
    setChat(newMsgs);
    setIsChatting(true);

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          vectorDbDir: runData.run_dir + "\\vector_db",
          collectionName: runData.doc_name.replace(".pdf", ""),
          question: currentMsg,
          memory: memory,
        }),
      });

      const data = await res.json();
      if (!res.ok) throw new Error(data?.error || "Chat failed");

      setChat([...newMsgs, { role: "assistant", content: data.answer || "No response" }]);
      if (data.memory) setMemory(data.memory);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Chat error");
      setChat(chat);
    } finally {
      setIsChatting(false);
    }
  }

  if (loading) {
    return (
      <main className="min-h-[calc(100vh-56px)] flex items-center justify-center">
        <div className="flex flex-col items-center gap-4 animate-pulse-soft">
          <Loader2 className="h-10 w-10 animate-spin text-accent" />
          <p className="text-sm font-medium text-muted">Loading analysis report...</p>
        </div>
      </main>
    );
  }

  if (error && !runData) {
    return (
      <main className="min-h-[calc(100vh-56px)] p-6 lg:p-10">
        <div className="mx-auto max-w-3xl animate-rise">
          <Link
            href="/"
            className="mb-6 inline-flex items-center gap-2 text-sm font-semibold text-muted hover:text-ink transition-colors"
          >
            <ArrowLeft className="h-4 w-4" /> Back to Dashboard
          </Link>
          <div className="panel p-8">
            <div className="empty-state">
              <div className="empty-state-icon">
                <FileText className="h-7 w-7" />
              </div>
              <h2 className="font-display text-xl text-ink mb-2">Error Loading Analysis</h2>
              <p className="text-sm text-muted">{error || "Run not found"}</p>
              <Link href="/" className="btn-primary mt-6">
                Return to Dashboard
              </Link>
            </div>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="flex flex-col h-[calc(100vh-56px)] font-sans text-ink overflow-hidden">
      {/* Top Bar */}
      <header className="shrink-0 flex items-center justify-between border-b border-line bg-paper px-6 py-3 animate-fade-in">
        <div className="flex items-center gap-4">
          <Link
            href="/"
            className="flex h-8 w-8 items-center justify-center rounded-lg bg-canvas text-muted transition-colors hover:bg-line hover:text-ink"
          >
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div>
            <h1 className="font-display text-xl text-ink leading-tight">{runData.doc_name}</h1>
            <p className="text-[11px] text-muted">
              Processed {new Date(runData.timestamp).toLocaleString()}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {/* File Switcher */}
          {availableFiles.length > 1 && (
            <div className="relative">
              <select
                value={previewFile}
                onChange={(e) => loadFile(e.target.value)}
                className="appearance-none rounded-lg border border-line bg-canvas pl-3 pr-8 py-2 text-xs font-medium text-ink outline-none focus:border-accent transition-colors cursor-pointer"
              >
                {availableFiles.map((f) => (
                  <option key={f.relative} value={f.relative}>
                    {f.name || f.relative}
                  </option>
                ))}
              </select>
              <ChevronDown className="pointer-events-none absolute right-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
            </div>
          )}

          {previewFile && (
            <a
              href={`/api/download?runDir=${encodeURIComponent(runData.run_dir)}&path=${encodeURIComponent(previewFile)}`}
              className="btn-ghost text-xs"
            >
              <Download className="h-3.5 w-3.5" />
              Export
            </a>
          )}
        </div>
      </header>

      {/* Content Grid */}
      <div className="flex-1 min-h-0 flex bg-paper">
        {/* Report Viewer (Centered) */}
        <div className="flex-1 overflow-auto p-6 lg:p-10">
          <div className="mx-auto max-w-5xl">
            {!previewFile ? (
              <div className="empty-state">
                <FileText className="h-12 w-12 text-muted/30 mb-4" />
                <p className="text-sm text-muted">No report available.</p>
              </div>
            ) : !previewContent ? (
              <div className="flex items-center justify-center py-20">
                <Loader2 className="h-6 w-6 animate-spin text-accent" />
              </div>
            ) : (
              <article
                className="prose prose-sm md:prose-base prose-slate max-w-none animate-fade-in
                  prose-headings:font-display prose-headings:font-medium prose-headings:text-ink
                  prose-a:text-accent prose-a:no-underline hover:prose-a:underline
                  prose-table:border prose-table:border-line prose-table:rounded-lg prose-table:overflow-hidden
                  prose-th:bg-canvas prose-th:p-3 prose-th:text-left prose-th:text-xs prose-th:uppercase prose-th:tracking-wider prose-th:text-muted prose-th:font-bold
                  prose-td:p-3 prose-td:border-t prose-td:border-line
                  prose-blockquote:border-l-4 prose-blockquote:border-accent prose-blockquote:bg-accent/5 prose-blockquote:px-4 prose-blockquote:py-2 prose-blockquote:rounded-r-lg
                  prose-li:marker:text-accent
                  prose-code:bg-canvas prose-code:px-1.5 prose-code:py-0.5 prose-code:rounded prose-code:text-xs prose-code:font-medium
                  prose-pre:bg-canvas prose-pre:border prose-pre:border-line prose-pre:rounded-xl prose-pre:p-0
                  prose-hr:border-line"
              >
                <ReactMarkdown 
                  remarkPlugins={[remarkGfm]}
                  components={{
                    pre: ({ node, ...props }) => (
                      <pre className="overflow-x-auto rounded-xl bg-canvas border border-line p-4 my-4 text-ink" {...props} />
                    ),
                    code: ({ node, className, children, ...props }) => {
                      const isBlock = className?.startsWith('language-') || (typeof children === 'string' && children.includes('\n'));
                      if (isBlock || className) {
                        return (
                          <code className="text-xs font-mono leading-relaxed whitespace-pre text-ink" {...props}>{children}</code>
                        );
                      }
                      return <code className="bg-canvas px-1.5 py-0.5 rounded text-xs font-medium text-ink" {...props}>{children}</code>;
                    },
                    table: ({ node, ...props }) => (
                      <div className="overflow-x-auto w-full max-w-full my-4">
                        <table className="w-full" {...props} />
                      </div>
                    ),
                  }}
                >
                  {previewContent}
                </ReactMarkdown>
              </article>
            )}
          </div>
        </div>
      </div>

      {/* Floating Chat Widget */}
      {isChatOpen && (
        <div
          className="fixed bottom-24 right-6 z-50 animate-rise"
          style={{ width: '40vw', minWidth: '400px', maxWidth: 'calc(100vw - 3rem)', height: '650px', maxHeight: 'calc(100vh - 120px)' }}
        >
          <div className="flex flex-col h-full bg-white rounded-2xl shadow-[0_8px_30px_rgb(0,0,0,0.12)] border border-line">
            {/* Chat Header */}
            <div className="shrink-0 border-b border-line px-5 py-4 bg-canvas rounded-t-2xl flex justify-between items-center">
              <div>
                <div className="flex items-center gap-2">
                  <MessageSquare className="h-4 w-4 text-accent" />
                  <h2 className="font-display text-lg text-ink">Tender Assistant</h2>
                </div>
                <p className="text-[11px] text-muted mt-0.5">
                  RAG-powered AI document analysis
                </p>
              </div>
              <button 
                onClick={() => setIsChatOpen(false)}
                className="p-2 hover:bg-line rounded-lg text-muted transition-colors"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Chat Messages — scrollable area */}
            <div className="flex-1 overflow-y-auto overscroll-contain p-4" style={{ minHeight: 0 }}>
              <div className="flex flex-col gap-4">
                {chat.length === 0 ? (
                  <div className="flex flex-col items-center justify-center text-center px-6 py-20">
                    <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-canvas text-muted/40 mb-4">
                      <MessageSquare className="h-7 w-7" />
                    </div>
                    <p className="text-sm font-medium text-muted">
                      What would you like to know?
                    </p>
                    <p className="text-xs text-muted/60 mt-1">
                      Try asking about clauses, budget, eligibility, or timeline.
                    </p>
                  </div>
                ) : (
                  chat.map((m, idx) => (
                    <div
                      key={idx}
                      className={`min-w-0 max-w-[85%] break-words rounded-xl px-4 py-3 text-sm animate-fade-in ${
                        m.role === "user"
                          ? "self-end bg-accent text-white rounded-br-sm"
                          : "self-start bg-canvas border border-line rounded-bl-sm"
                      }`}
                    >
                      {m.role === "assistant" ? (
                        <>
                          <p className="mb-2 text-[10px] font-bold uppercase tracking-wider text-accent">
                            AI Assistant
                          </p>
                          <article
                            className="prose prose-sm max-w-full text-ink overflow-x-auto
                              prose-headings:font-display prose-headings:font-semibold prose-headings:text-ink prose-headings:text-sm prose-headings:mt-3 prose-headings:mb-1.5
                              prose-p:my-1.5 prose-p:leading-relaxed
                              prose-a:text-accent prose-a:no-underline hover:prose-a:underline
                              prose-ul:my-1.5 prose-ol:my-1.5 prose-li:my-0.5 prose-li:marker:text-accent
                              prose-strong:text-ink prose-strong:font-semibold
                              prose-blockquote:border-l-2 prose-blockquote:border-accent prose-blockquote:bg-accent/5 prose-blockquote:px-3 prose-blockquote:py-1 prose-blockquote:rounded-r-md prose-blockquote:my-2 prose-blockquote:text-xs
                              prose-table:text-xs prose-table:border prose-table:border-line prose-table:rounded-lg
                              prose-th:bg-canvas prose-th:p-2 prose-th:text-left prose-th:text-[10px] prose-th:uppercase prose-th:tracking-wider prose-th:text-muted prose-th:font-bold prose-th:whitespace-nowrap
                              prose-td:p-2 prose-td:border-t prose-td:border-line
                              prose-code:bg-canvas prose-code:px-1 prose-code:py-0.5 prose-code:rounded prose-code:text-xs prose-code:font-medium prose-code:break-words
                              prose-hr:border-line prose-hr:my-3"
                          >
                            <ReactMarkdown 
                              remarkPlugins={[remarkGfm]}
                              components={{
                                table: ({ node, ...props }) => (
                                  <div className="overflow-x-auto w-full max-w-full my-2 pb-1">
                                    <table className="w-full min-w-max" {...props} />
                                  </div>
                                )
                              }}
                            >
                              {m.content}
                            </ReactMarkdown>
                          </article>
                        </>
                      ) : (
                        <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>
                      )}
                    </div>
                  ))
                )}
                {isChatting && (
                  <div className="self-start min-w-0 max-w-[85%] rounded-xl rounded-bl-sm bg-canvas border border-line px-4 py-3 animate-fade-in">
                    <div className="flex items-center gap-2">
                      <Loader2 className="h-4 w-4 animate-spin text-accent" />
                      <span className="text-xs text-muted">Analyzing document...</span>
                    </div>
                  </div>
                )}
                <div ref={chatEndRef} />
              </div>
            </div>

            {/* Chat Input */}
            <div className="shrink-0 border-t border-line p-4 bg-paper rounded-b-2xl">
              {error && runData && (
                <p className="mb-2 text-xs text-danger">{error}</p>
              )}
              <div className="flex gap-2">
                <input
                  className="flex-1 rounded-xl border border-line bg-canvas/60 px-4 py-3 text-sm outline-none placeholder:text-muted/50 focus:border-accent focus:bg-white focus:shadow-glow transition-all"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Message assistant..."
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      void onSendChat();
                    }
                  }}
                />
                <button
                  onClick={() => void onSendChat()}
                  disabled={isChatting || !question.trim()}
                  className="flex h-[46px] w-[46px] shrink-0 items-center justify-center rounded-xl bg-accent text-white transition-all hover:bg-accent-dark hover:shadow-glow disabled:opacity-40 disabled:hover:shadow-none active:scale-95"
                >
                  <Send className="h-4 w-4" />
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Chat FAB (Floating Action Button) */}
      {!isChatOpen && (
        <button
          onClick={() => setIsChatOpen(true)}
          className="fixed bottom-8 right-8 h-14 w-14 rounded-full bg-accent text-white shadow-lg hover:shadow-xl hover:scale-105 active:scale-95 transition-all flex items-center justify-center z-50 animate-fade-in"
        >
          <MessageSquare className="h-6 w-6" />
        </button>
      )}
    </main>
  );
}
