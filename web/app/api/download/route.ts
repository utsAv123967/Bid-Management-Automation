import { createReadStream, promises as fs } from "node:fs";
import path from "node:path";

const ROOT = path.resolve(process.cwd(), "..");

function ensureInside(base: string, candidate: string): string {
  const resolved = path.resolve(candidate);
  if (!resolved.startsWith(path.resolve(base))) {
    throw new Error("Invalid path");
  }
  return resolved;
}

function mimeFor(file: string): string {
  const ext = path.extname(file).toLowerCase();
  if (ext === ".md") return "text/markdown; charset=utf-8";
  if (ext === ".json") return "application/json; charset=utf-8";
  if (ext === ".txt") return "text/plain; charset=utf-8";
  if (ext === ".csv") return "text/csv; charset=utf-8";
  if (ext === ".png") return "image/png";
  if (ext === ".jpg" || ext === ".jpeg") return "image/jpeg";
  if (ext === ".webp") return "image/webp";
  return "application/octet-stream";
}

export async function GET(req: Request) {
  try {
    const { searchParams } = new URL(req.url);
    const runDir = String(searchParams.get("runDir") || "");
    const rel = String(searchParams.get("path") || "");

    if (!runDir || !rel) {
      return new Response(JSON.stringify({ error: "Missing runDir/path" }), { status: 400 });
    }

    const safeRunDir = ensureInside(ROOT, runDir);
    const target = ensureInside(safeRunDir, path.join(safeRunDir, rel));
    await fs.access(target);

    const stream = createReadStream(target);
    const webStream = new ReadableStream({
      start(controller) {
        stream.on("data", (chunk) => controller.enqueue(chunk));
        stream.on("end", () => controller.close());
        stream.on("error", (err) => controller.error(err));
      },
      cancel() {
        stream.destroy();
      }
    });

    const headers = new Headers();
    headers.set("Content-Type", mimeFor(target));
    headers.set("Content-Disposition", `attachment; filename="${path.basename(target)}"`);

    return new Response(webStream, { headers });
  } catch (e) {
    const msg = e instanceof Error ? e.message : "Unexpected download error";
    return new Response(JSON.stringify({ error: msg }), {
      status: 500,
      headers: { "Content-Type": "application/json" }
    });
  }
}
