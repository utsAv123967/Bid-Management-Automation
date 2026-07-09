import { promises as fs } from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";

export async function GET(req: Request) {
  try {
    const { searchParams } = new URL(req.url);
    const runDir = searchParams.get("runDir");

    if (!runDir) {
      return NextResponse.json({ error: "Missing runDir parameter" }, { status: 400 });
    }

    // Verify the runDir is within the expected output directory
    const ROOT = path.resolve(process.cwd(), "..");
    const outputDir = path.join(ROOT, "output");
    const absoluteRunDir = path.resolve(runDir);

    if (!absoluteRunDir.startsWith(outputDir)) {
      return NextResponse.json({ error: "Invalid runDir" }, { status: 403 });
    }

    const resultPath = path.join(absoluteRunDir, "result.json");
    const errorPath = path.join(absoluteRunDir, "error.json");

    // Check for error first
    try {
      const errorContent = await fs.readFile(errorPath, "utf-8");
      const errorData = JSON.parse(errorContent);
      return NextResponse.json({ status: "error", error: errorData.error || "Unknown error in backend" });
    } catch {
      // No error file, proceed to check result
    }

    // Check for result
    try {
      const resultContent = await fs.readFile(resultPath, "utf-8");
      const resultData = JSON.parse(resultContent);
      return NextResponse.json({ status: "complete", data: resultData });
    } catch {
      // Neither file exists, so it's still processing
      return NextResponse.json({ status: "processing" });
    }
  } catch (e) {
    const msg = e instanceof Error ? e.message : "Unexpected status error";
    return NextResponse.json({ error: msg }, { status: 500 });
  }
}
