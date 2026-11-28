import { json, requirePaidUser, WORKER_URL, workerHeaders } from "@/lib/server";

// Upload a video file. The multipart body is streamed straight through to the worker, never buffered here.
export async function POST(req: Request) {
  const gate = await requirePaidUser();
  if ("error" in gate) return gate.error;

  const type = req.headers.get("content-type") ?? "";
  if (!type.startsWith("multipart/form-data") || !req.body) return json(400, { detail: "Expected a file upload" });

  const res = await fetch(`${WORKER_URL}/jobs/upload`, {
    method: "POST",
    headers: workerHeaders(gate.userId, { "Content-Type": type }),
    body: req.body,
    // @ts-expect-error -- Node's fetch needs duplex for a streamed request body
    duplex: "half",
  }).catch(() => null);
  if (!res) return json(503, { detail: "The clipping engine isn't running." });
  return new Response(res.body, { status: res.status, headers: { "Content-Type": "application/json" } });
}
