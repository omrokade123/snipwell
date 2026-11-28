import { json, requirePaidUser, WORKER_URL, workerHeaders } from "@/lib/server";

// Start clipping a link. Signed-in users with an active plan only.
export async function POST(req: Request) {
  const gate = await requirePaidUser();
  if ("error" in gate) return gate.error;

  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return json(400, { detail: "Invalid request" });
  }
  const res = await fetch(`${WORKER_URL}/jobs`, {
    method: "POST",
    headers: workerHeaders(gate.userId, { "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  }).catch(() => null);
  if (!res) return json(503, { detail: "The clipping engine isn't running." });
  return new Response(res.body, { status: res.status, headers: { "Content-Type": "application/json" } });
}
