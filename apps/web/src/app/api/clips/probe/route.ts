import { json, requirePaidUser, WORKER_URL, workerHeaders } from "@/lib/server";

// Video details for the Configure page (title, channel, thumbnail, length), without downloading it.
export async function POST(req: Request) {
  const gate = await requirePaidUser();
  if ("error" in gate) return gate.error;
  const body = await req.json().catch(() => null);
  if (!body?.url) return json(400, { detail: "Missing link" });
  const res = await fetch(`${WORKER_URL}/probe`, {
    method: "POST",
    headers: workerHeaders(gate.userId, { "Content-Type": "application/json" }),
    body: JSON.stringify({ url: body.url }),
  }).catch(() => null);
  if (!res) return json(503, { detail: "The clipping engine isn't running." });
  return new Response(res.body, { status: res.status, headers: { "Content-Type": "application/json" } });
}
