import { promises as fs } from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";

const ROOT = path.resolve(process.cwd(), "..");
const OUTPUT_DIR = path.join(ROOT, "output");

export async function GET() {
  try {
    const entries = await fs.readdir(OUTPUT_DIR, { withFileTypes: true });
    
    const runs = [];
    
    for (const entry of entries) {
      if (!entry.isDirectory() || entry.name === "uploads") continue;
      
      const runDir = path.join(OUTPUT_DIR, entry.name);
      const resultPath = path.join(runDir, "result.json");
      
      try {
        const resultContent = await fs.readFile(resultPath, "utf-8");
        const resultData = JSON.parse(resultContent);
        
        runs.push({
          id: entry.name,
          doc_name: resultData.doc_name,
          run_dir: resultData.run_dir,
          timestamp: parseInt(entry.name.split("_").pop() || "0", 10),
          files: resultData.files || [],
        });
      } catch (err) {
        // Skip runs that are currently processing or failed (no result.json)
        continue;
      }
    }
    
    // Sort by timestamp descending (newest first)
    runs.sort((a, b) => b.timestamp - a.timestamp);
    
    return NextResponse.json({ runs });
  } catch (e) {
    const msg = e instanceof Error ? e.message : "Unexpected error fetching runs";
    return NextResponse.json({ error: msg }, { status: 500 });
  }
}

export async function DELETE() {
  try {
    const entries = await fs.readdir(OUTPUT_DIR, { withFileTypes: true });
    let deletedCount = 0;
    
    for (const entry of entries) {
      if (!entry.isDirectory() || entry.name === "uploads") continue;
      
      const runDir = path.join(OUTPUT_DIR, entry.name);
      await fs.rm(runDir, { recursive: true, force: true });
      deletedCount++;
    }
    
    return NextResponse.json({ success: true, deleted: deletedCount });
  } catch (e) {
    const msg = e instanceof Error ? e.message : "Unexpected error formatting database";
    return NextResponse.json({ error: msg }, { status: 500 });
  }
}
