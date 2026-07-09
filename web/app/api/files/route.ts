import { promises as fs } from "node:fs";
import path from "node:path";

import { NextResponse } from "next/server";

const ROOT = path.resolve(process.cwd(), "..");

function ensureInside(base: string, candidate: string): string {
  const resolved = path.resolve(candidate);
  if (!resolved.startsWith(path.resolve(base))) {
    throw new Error("Invalid path");
  }
  return resolved;
}

export async function GET(req: Request) {
  try {
    const { searchParams } = new URL(req.url);
    const runDir = String(searchParams.get("runDir") || "");
    const rel = String(searchParams.get("path") || "");

    if (!runDir || !rel) {
      return NextResponse.json({ error: "Missing runDir/path" }, { status: 400 });
    }

    const safeRunDir = ensureInside(ROOT, runDir);
    const target = ensureInside(safeRunDir, path.join(safeRunDir, rel));

    const content = await fs.readFile(target, "utf-8");
    return NextResponse.json({ content });
  } catch (e) {
    const msg = e instanceof Error ? e.message : "Unexpected file preview error";
    return NextResponse.json({ error: msg }, { status: 500 });
  }
}
