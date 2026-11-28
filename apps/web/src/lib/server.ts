import "server-only";
import { auth, currentUser } from "@clerk/nextjs/server";
import DodoPayments from "dodopayments";
import { isPaid, planFrom } from "./plan";

export const WORKER_URL = process.env.WORKER_URL ?? "http://127.0.0.1:8787";
export const APP_URL = process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3000";

export const clerkReady = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY && process.env.CLERK_SECRET_KEY);
export const dodoReady = Boolean(process.env.DODO_PAYMENTS_API_KEY);
// Off until the site is live on a domain (Dodo needs one). When off, signing in is enough to clip.
export const billingEnabled = process.env.NEXT_PUBLIC_BILLING_ENABLED === "true";

export function dodo() {
  return new DodoPayments({
    bearerToken: process.env.DODO_PAYMENTS_API_KEY,
    environment: process.env.DODO_PAYMENTS_ENVIRONMENT === "live_mode" ? "live_mode" : "test_mode",
  });
}

export function workerHeaders(userId: string, extra: Record<string, string> = {}) {
  return { "X-Worker-Key": process.env.WORKER_API_KEY ?? "", "X-User-Id": userId, ...extra };
}

export const json = (status: number, body: unknown) => Response.json(body, { status });

/** Signed-in user who has an active plan, or a ready-made error response. */
export async function requirePaidUser(): Promise<{ userId: string } | { error: Response }> {
  if (!clerkReady) return { error: json(503, { detail: "Sign-in isn't configured yet." }) };
  const { userId } = await auth();
  if (!userId) return { error: json(401, { detail: "Sign in to generate clips.", code: "signin" }) };
  if (!billingEnabled) return { userId };
  const user = await currentUser();
  if (!isPaid(planFrom(user?.publicMetadata))) {
    return { error: json(402, { detail: "Choose a plan to generate clips.", code: "plan" }) };
  }
  return { userId };
}
