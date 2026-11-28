import { auth, currentUser } from "@clerk/nextjs/server";
import { planFrom } from "@/lib/plan";
import { clerkReady, dodo, dodoReady, json } from "@/lib/server";

// Dodo's customer portal: update card, see invoices, cancel.
export async function POST() {
  if (!clerkReady || !dodoReady) return json(503, { detail: "Billing isn't configured yet." });
  const { userId } = await auth();
  if (!userId) return json(401, { detail: "Sign in first", code: "signin" });
  const plan = planFrom((await currentUser())?.publicMetadata);
  if (!plan?.customer_id) return json(404, { detail: "No subscription yet" });
  const session = await dodo().customers.customerPortal.create(plan.customer_id);
  return json(200, { url: session.link });
}
