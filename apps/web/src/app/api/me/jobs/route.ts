import { auth } from "@clerk/nextjs/server";
import { clerkReady, json, WORKER_URL, workerHeaders } from "@/lib/server";

// The signed-in user's own videos.
export async function GET() {
  if (!clerkReady) return json(503, { detail: "Sign-in isn't configured yet." });
  const { userId } = await auth();
  if (!userId) return json(401, { detail: "Sign in first", code: "signin" });
  const res = await fetch(`${WORKER_URL}/jobs?user_id=${encodeURIComponent(userId)}`, {
    headers: workerHeaders(userId),
    cache: "no-store",
  }).catch(() => null);
  if (!res) return json(503, { detail: "The clipping engine isn't running." });
  return new Response(res.body, { status: res.status, headers: { "Content-Type": "application/json" } });
}
