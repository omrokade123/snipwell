import { clerkClient } from "@clerk/nextjs/server";
import { Webhook } from "standardwebhooks";
import type { Plan, PlanStatus } from "@/lib/plan";

// Dodo → us. Signature-checked with the Standard Webhooks scheme; the only place a plan is granted.
const STATUS_BY_EVENT: Record<string, PlanStatus> = {
  "subscription.active": "active",
  "subscription.renewed": "active",
  "subscription.plan_changed": "active",
  "subscription.unpaused": "active",
  "subscription.on_hold": "on_hold",
  "subscription.past_due": "past_due",
  "subscription.paused": "paused",
  "subscription.cancelled": "cancelled",
  "subscription.expired": "expired",
  "subscription.failed": "failed",
};

interface SubscriptionPayload {
  subscription_id: string;
  product_id: string;
  status?: PlanStatus;
  next_billing_date?: string;
  metadata?: Record<string, string>;
  customer?: { customer_id: string; email: string };
}

export async function POST(req: Request) {
  const secret = process.env.DODO_PAYMENTS_WEBHOOK_KEY;
  if (!secret) return new Response("Webhook secret not configured", { status: 503 });

  const raw = await req.text();
  try {
    await new Webhook(secret).verify(raw, {
      "webhook-id": req.headers.get("webhook-id") ?? "",
      "webhook-signature": req.headers.get("webhook-signature") ?? "",
      "webhook-timestamp": req.headers.get("webhook-timestamp") ?? "",
    });
  } catch {
    return new Response("Invalid signature", { status: 400 });
  }

  const event = JSON.parse(raw) as { type: string; data: SubscriptionPayload };
  const status = STATUS_BY_EVENT[event.type];
  if (!status) return new Response(null, { status: 200 }); // payment.* and other events: nothing to do

  const sub = event.data;
  const clerk = await clerkClient();
  let userId = sub.metadata?.clerk_user_id;
  if (!userId && sub.customer?.email) {
    // Fallback for subscriptions created outside our checkout: match on email.
    const found = await clerk.users.getUserList({ emailAddress: [sub.customer.email], limit: 1 });
    userId = found.data[0]?.id;
  }
  if (!userId) {
    console.warn("[dodo] no user for subscription", sub.subscription_id);
    return new Response(null, { status: 200 });
  }

  const plan: Plan = {
    status,
    product_id: sub.product_id,
    subscription_id: sub.subscription_id,
    customer_id: sub.customer?.customer_id ?? "",
    next_billing_date: sub.next_billing_date,
    updated_at: new Date().toISOString(),
  };
  await clerk.users.updateUserMetadata(userId, { publicMetadata: { plan } });
  return new Response(null, { status: 200 });
}
