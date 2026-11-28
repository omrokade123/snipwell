// Shapes returned by the worker (apps/worker/snipwell/pipeline.py). Day 4 moves these to Supabase rows.

export type Stage = "queued" | "downloading" | "transcribing" | "picking" | "rendering" | "done" | "failed";
export type Layout = "crop" | "split" | "screen" | "fit";

export interface Clip {
  index: number;
  start: number;
  end: number;
  duration: number;
  title: string;
  title_lines: [string, string];
  score: number;
  reason: string;
  cold_open: [number, number] | null;
  transcript: string;
  layouts: Layout[];
  file: string;
  thumb: string;
}

export interface Job {
  id: string;
  source?: string;
  stage: Stage;
  progress: number;
  error: string | null;
  planned: number;
  meta: { title?: string; duration?: number; language?: string; filename?: string; thumbnail?: string };
  clips: Clip[];
}

export const API = "/api/worker";
export const mediaUrl = (jobId: string, path: string) => `${API}/files/${jobId}/${path}`;

export const ALLOWED_UPLOADS = [".mp4", ".mov", ".webm", ".mkv", ".m4v", ".avi"];
export const MAX_UPLOAD_BYTES = 4 * 1024 * 1024 * 1024;

export async function readError(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((d: { msg: string }) => d.msg).join(", ");
  } catch {}
  return `${res.status} ${res.statusText}`;
}
