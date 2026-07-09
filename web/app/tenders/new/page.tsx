"use client";

import { useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  FileText,
  Loader2,
  UploadCloud,
  RefreshCw,
  CheckCircle2,
  X,
} from "lucide-react";

import type { AnalysisKey, RunResult } from "@/lib/types";

const ANALYSES: Array<{ key: AnalysisKey; label: string; desc: string; defaultChecked?: boolean }> = [
  { key: "exec_summary", label: "Executive Summary", desc: "High-level overview and key findings", defaultChecked: true },
  { key: "eligibility", label: "Eligibility Analysis", desc: "Qualification and eligibility criteria review" },
  { key: "technical", label: "Technical Scope", desc: "Technical requirements and specifications" },
  { key: "financial", label: "Financial Analysis", desc: "Budget, pricing, and financial terms" },
  { key: "legal", label: "Legal & Contractual", desc: "Legal obligations and contract terms" },
  { key: "compliance", label: "Compliance & Documentation", desc: "Regulatory compliance requirements" },
  { key: "timeline", label: "Timeline & Milestones", desc: "Project schedule and key deadlines" },
  { key: "risk", label: "Risk Assessment", desc: "Identify and evaluate potential risks" },
  { key: "strategic", label: "Strategic Alignment", desc: "Alignment with business objectives" },
];

export default function NewAnalysis() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<FileList | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [checked, setChecked] = useState<Record<AnalysisKey, boolean>>(() => {
    const initial = {} as Record<AnalysisKey, boolean>;
    ANALYSES.forEach((a) => {
      initial[a.key] = Boolean(a.defaultChecked);
    });
    return initial;
  });
  const [fastMode, setFastMode] = useState(false);
  const [extractTables, setExtractTables] = useState(true);
  const [extractImages, setExtractImages] = useState(true);

  const [isProcessing, setIsProcessing] = useState(false);
  const [error, setError] = useState("");

  const selectedKeys = useMemo(
    () => Object.entries(checked).filter(([, v]) => v).map(([k]) => k as AnalysisKey),
    [checked]
  );

  function handleDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragOver(false);
    if (e.dataTransfer.files?.length) {
      setFiles(e.dataTransfer.files);
    }
  }

  function clearFile() {
    setFiles(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  async function pollStatus(runDir: string): Promise<RunResult> {
    while (true) {
      await new Promise((resolve) => setTimeout(resolve, 5000));
      const res = await fetch(`/api/status?runDir=${encodeURIComponent(runDir)}`);
      const data = await res.json();

      if (!res.ok || data.error) {
        throw new Error(data?.error || "Status check failed");
      }
      if (data.status === "error") throw new Error(data.error);
      if (data.status === "complete") return data.data as RunResult;
    }
  }

  async function onProcess() {
    setError("");
    if (!files || files.length === 0) {
      setError("Please upload at least one PDF.");
      return;
    }
    if (selectedKeys.length === 0) {
      setError("Select at least one analysis dimension.");
      return;
    }

    setIsProcessing(true);
    try {
      const file = files[0];
      const form = new FormData();
      form.append("file", file);
      form.append("dimensions", JSON.stringify(selectedKeys));
      form.append("fastMode", String(fastMode));
      form.append("extractTables", String(extractTables));
      form.append("extractImages", String(extractImages));

      const res = await fetch("/api/process", {
        method: "POST",
        body: form,
      });
      const initData = await res.json();

      if (!res.ok || initData.error) {
        throw new Error(initData?.error || "Failed to start processing");
      }

      const finalData = await pollStatus(initData.runDir);
      const runId = finalData.run_dir.split(/\\|\//).pop();
      if (runId) {
        router.push(`/tenders/${runId}`);
      }
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Unexpected processing error";
      setError(msg);
      setIsProcessing(false);
    }
  }

  return (
    <main className="min-h-[calc(100vh-56px)] flex items-start justify-center p-6 lg:p-10 font-sans text-ink">
      <div className="w-full max-w-2xl animate-rise">
        {/* Card */}
        <div className="panel p-8 lg:p-10">
          {/* Header */}
          <div className="mb-8">
            <div className="section-header mb-3">
              <div className="section-icon">
                <RefreshCw className="h-5 w-5" />
              </div>
              <h1 className="font-display text-2xl text-ink">Intelligence Ingestion Portal</h1>
            </div>
            <p className="text-sm text-muted ml-[52px]">
              Initialize the multi-agent analysis engine by providing structured or unstructured
              tender documentation.
            </p>
          </div>

          {/* Error */}
          {error && (
            <div className="mb-6 flex items-center gap-3 rounded-xl border border-danger-border bg-danger-light p-4 text-sm text-danger animate-fade-in">
              <X className="h-4 w-4 shrink-0" />
              {error}
            </div>
          )}

          {/* Upload Area */}
          <label
            className={`relative flex cursor-pointer flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed px-6 py-14 transition-all duration-200 ${
              dragOver
                ? "border-accent bg-accent/5 scale-[1.01]"
                : files
                ? "border-success/40 bg-success/5"
                : "border-line bg-canvas/40 hover:border-accent/40 hover:bg-canvas/60"
            }`}
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={handleDrop}
          >
            {files && files.length > 0 ? (
              <>
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-success/10 text-success">
                  <CheckCircle2 className="h-7 w-7" />
                </div>
                <div className="text-center">
                  <p className="font-semibold text-ink">{files[0].name}</p>
                  <p className="mt-1 text-xs text-muted">
                    {(files[0].size / (1024 * 1024)).toFixed(2)} MB
                  </p>
                </div>
                <button
                  type="button"
                  onClick={(e) => {
                    e.preventDefault();
                    clearFile();
                  }}
                  className="mt-2 text-xs font-semibold text-danger hover:underline"
                >
                  Remove file
                </button>
              </>
            ) : (
              <>
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-canvas text-muted">
                  <UploadCloud className="h-7 w-7" />
                </div>
                <div className="text-center">
                  <p className="font-semibold text-ink">Select or drag PDF</p>
                  <p className="mt-1 text-[11px] font-bold uppercase tracking-widest text-muted/60">
                    Maximum payload 50MB
                  </p>
                </div>
              </>
            )}
            <input
              ref={fileInputRef}
              type="file"
              accept="application/pdf"
              className="hidden"
              onChange={(e) => setFiles(e.target.files)}
            />
          </label>

          {/* Analysis Dimensions */}
          <div className="mt-8">
            <h2 className="text-sm font-bold uppercase tracking-wider text-muted/80 mb-4">
              Analysis Dimensions
            </h2>
            <div className="grid gap-2.5 sm:grid-cols-2">
              {ANALYSES.map((a) => {
                const isChecked = checked[a.key];
                return (
                  <label
                    key={a.key}
                    className={`flex cursor-pointer items-start gap-3 rounded-xl border px-4 py-3 transition-all duration-150 ${
                      isChecked
                        ? "border-accent/30 bg-accent/5 shadow-sm"
                        : "border-line bg-white hover:border-accent/20 hover:bg-canvas/40"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={isChecked}
                      onChange={(e) =>
                        setChecked((prev) => ({ ...prev, [a.key]: e.target.checked }))
                      }
                      className="mt-0.5 h-4 w-4 rounded border-line text-accent accent-accent"
                    />
                    <div className="min-w-0">
                      <span className="text-sm font-semibold text-ink">{a.label}</span>
                      <p className="text-[11px] text-muted leading-snug mt-0.5">{a.desc}</p>
                    </div>
                  </label>
                );
              })}
            </div>
          </div>

          {/* Extraction Options */}
          <div className="mt-8">
            <h2 className="text-sm font-bold uppercase tracking-wider text-muted/80 mb-4">
              Extraction Options
            </h2>
            <div className="space-y-2.5">
              <label className="flex cursor-pointer items-center gap-3 rounded-xl border border-line bg-white px-4 py-3 text-sm transition-colors hover:border-accent/20 hover:bg-canvas/40">
                <input
                  type="checkbox"
                  checked={fastMode}
                  onChange={(e) => setFastMode(e.target.checked)}
                  className="h-4 w-4 accent-accent"
                />
                <div>
                  <span className="font-semibold text-ink">Fast text extraction</span>
                  <p className="text-[11px] text-muted mt-0.5">
                    Skip OCR, use embedded text. Best for digital PDFs.
                  </p>
                </div>
              </label>
              <label className="flex cursor-pointer items-center gap-3 rounded-xl border border-line bg-white px-4 py-3 text-sm transition-colors hover:border-accent/20 hover:bg-canvas/40">
                <input
                  type="checkbox"
                  checked={extractTables}
                  onChange={(e) => setExtractTables(e.target.checked)}
                  className="h-4 w-4 accent-accent"
                />
                <div>
                  <span className="font-semibold text-ink">Extract &amp; summarize tables</span>
                  <p className="text-[11px] text-muted mt-0.5">
                    AI-powered table structure extraction and summarization.
                  </p>
                </div>
              </label>
              <label className="flex cursor-pointer items-center gap-3 rounded-xl border border-line bg-white px-4 py-3 text-sm transition-colors hover:border-accent/20 hover:bg-canvas/40">
                <input
                  type="checkbox"
                  checked={extractImages}
                  onChange={(e) => setExtractImages(e.target.checked)}
                  className="h-4 w-4 accent-accent"
                />
                <div>
                  <span className="font-semibold text-ink">Extract &amp; describe images</span>
                  <p className="text-[11px] text-muted mt-0.5">
                    Vision model describes figures and diagrams.
                  </p>
                </div>
              </label>
            </div>
          </div>

          {/* Submit Button */}
          <button
            onClick={onProcess}
            disabled={isProcessing}
            className={`mt-10 w-full btn-primary py-4 text-base justify-center ${
              isProcessing ? "opacity-60 cursor-not-allowed" : ""
            }`}
          >
            {isProcessing ? (
              <Loader2 className="h-5 w-5 animate-spin" />
            ) : (
              <span className="flex items-center gap-2">
                Initialize AI Engine
                <ArrowRight className="h-4 w-4" />
              </span>
            )}
            {isProcessing && "Processing Document (This may take a few minutes)..."}
          </button>
        </div>
      </div>
    </main>
  );
}
