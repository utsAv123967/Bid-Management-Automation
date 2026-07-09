export type AnalysisKey =
  | "exec_summary"
  | "eligibility"
  | "technical"
  | "financial"
  | "legal"
  | "compliance"
  | "timeline"
  | "risk"
  | "strategic";

export type RunResult = {
  doc_name: string;
  run_dir: string;
  vector_db_dir: string;
  collection_name: string;
  summary_path: string;
  log: string;
  files: Array<{
    relative: string;
    name: string;
    abs: string;
    ext: string;
  }>;
};
