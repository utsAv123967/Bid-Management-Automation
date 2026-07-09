import { promises as fs } from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { NextResponse } from "next/server";

export const maxDuration = 900; // Keep just in case, but response is now immediate

const ROOT = path.resolve(process.cwd(), "..");

export async function POST(req: Request) {
  try {
    const data = await req.formData();
    const file = data.get("file") as File | null;
    const dimensionsRaw = String(data.get("dimensions") || "[]");
    const fastMode = String(data.get("fastMode") || "false") === "true";
    const extractTables = String(data.get("extractTables") || "true") === "true";
    const extractImages = String(data.get("extractImages") || "true") === "true";

    if (!file) {
      return NextResponse.json({ error: "Missing PDF file" }, { status: 400 });
    }

    const stamp = Date.now().toString();
    const uploadDir = path.join(ROOT, "output", "uploads");
    await fs.mkdir(uploadDir, { recursive: true });

    const safeName = file.name.replace(/[^a-zA-Z0-9._-]/g, "_");
    const sourcePath = path.join(uploadDir, `${stamp}_${safeName}`);

    const buffer = Buffer.from(await file.arrayBuffer());
    await fs.writeFile(sourcePath, buffer);

    const runDir = path.join(ROOT, "output", `${path.parse(safeName).name}_${stamp}`);
    const resultPath = path.join(runDir, "result.json");

    // Ensure the target directory exists so Python can write result.json safely
    await fs.mkdir(runDir, { recursive: true });

    const args = [
      "-m",
      "src.web_bridge",
      "process",
      "--pdf",
      sourcePath,
      "--run-dir",
      runDir,
      "--dimensions",
      dimensionsRaw,
      "--async-out",
      resultPath
    ];

    if (fastMode) args.push("--fast-mode");
    if (!extractTables) args.push("--skip-tables");
    if (!extractImages) args.push("--skip-images");

    // Spawn Python in detached background mode
    const py = spawn("python", args, {
      cwd: ROOT,
      env: process.env,
      detached: true,
      stdio: "ignore" // Ignore stdio to let the process completely detach
    });
    
    // Unref allows the Node process to exit without waiting for Python
    py.unref();

    return NextResponse.json({ 
      status: "processing", 
      runDir, 
      doc_name: file.name 
    });

  } catch (e) {
    const msg = e instanceof Error ? e.message : "Unexpected process error";
    return NextResponse.json({ error: msg }, { status: 500 });
  }
}
