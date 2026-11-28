import { auth } from "@clerk/nextjs/server";
import { clerkReady, json } from "@/lib/server";

// Fast first look at a link (well under a second): YouTube's oEmbed for title and channel,
// the thumbnail straight from the video id. The slower full lookup (length) runs separately.
const YT_ID = /(?:youtu\.be\/|youtube\.com\/(?:watch\?(?:.*&)?v=|shorts\/|live\/|embed\/))([\w-]{11})/;

export async function POST(req: Request) {
  if (!clerkReady) return json(503, { detail: "Sign-in isn't configured yet." });
  const { userId } = await auth();
  if (!userId) return json(401, { detail: "Sign in first", code: "signin" });
  const body = await req.json().catch(() => null);
  const url: string | undefined = body?.url;
  if (!url) return json(400, { detail: "Missing link" });

  const id = url.match(YT_ID)?.[1];
  if (!id) return json(200, {}); // not YouTube: the full lookup fills everything in
  const oembed = await fetch(`https://www.youtube.com/oembed?format=json&url=${encodeURIComponent(`https://www.youtube.com/watch?v=${id}`)}`, {
    signal: AbortSignal.timeout(3000),
  })
    .then((r) => (r.ok ? r.json() : null))
    .catch(() => null);
  return json(200, {
    thumbnail: `https://i.ytimg.com/vi/${id}/hqdefault.jpg`,
    title: oembed?.title,
    channel: oembed?.author_name,
  });
}
