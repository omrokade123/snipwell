// A user's plan lives on their Clerk user (publicMetadata.plan), written only by the Dodo webhook.
// Day 4 moves it to Supabase; the shape stays the same.

export type PlanStatus = "active" | "on_hold" | "cancelled" | "expired" | "failed" | "paused" | "past_due" | "pending";

export interface Plan {
  status: PlanStatus;
  product_id: string;
  subscription_id: string;
  customer_id: string;
  next_billing_date?: string;
  updated_at: string;
}

export function planFrom(publicMetadata: unknown): Plan | null {
  const plan = (publicMetadata as { plan?: Plan } | null)?.plan;
  return plan && typeof plan.status === "string" ? plan : null;
}

export function isPaid(plan: Plan | null): boolean {
  return plan?.status === "active";
}
