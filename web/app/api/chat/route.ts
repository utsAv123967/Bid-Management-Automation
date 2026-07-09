import path from "node:path";
import { spawn } from "node:child_process";

import { NextResponse } from "next/server";

const ROOT = path.resolve(process.cwd(), "..");

function runPython(args: string[]): Promise<string> {
  return new Promise((resolve, reject) => {
    const py = spawn("python", args, {
      cwd: ROOT,
      env: process.env,
      stdio: ["ignore", "pipe", "pipe"]
    });

    let out = "";
    let err = "";

    py.stdout.on("data", (d) => {
      out += d.toString();
    });
    py.stderr.on("data", (d) => {
      err += d.toString();
    });

    py.on("close", (code) => {
      if (code !== 0) {
        reject(new Error(err || `python exited with code ${code}`));
        return;
      }
      resolve(out.trim());
    });
  });
}

export async function POST(req: Request) {
  try {
    const body = await req.json();
    const vectorDbDir = String(body?.vectorDbDir || "");
    const collectionName = String(body?.collectionName || "");
    const question = String(body?.question || "");
    const memory = JSON.stringify(body?.memory || {});

    if (!vectorDbDir || !collectionName || !question) {
      return NextResponse.json({ error: "Missing chat parameters" }, { status: 400 });
    }

    const raw = await runPython([
      "-m",
      "src.web_bridge",
      "chat",
      "--vector-db-dir",
      vectorDbDir,
      "--collection-name",
      collectionName,
      "--question",
      question,
      "--memory",
      memory
    ]);

    const payload = JSON.parse(raw);
    return NextResponse.json(payload);
  } catch (e) {
    const msg = e instanceof Error ? e.message : "Unexpected chat error";
    return NextResponse.json({ error: msg }, { status: 500 });
  }
}
