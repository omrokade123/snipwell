import { auth, currentUser } from "@clerk/nextjs/server";
import { isPaid, planFrom } from "@/lib/plan";
import { clerkReady, json } from "@/lib/server";

// Lets the success page wait for the payment webhook to land.
export async function GET() {
  if (!clerkReady) return json(200, { signedIn: false, paid: false, plan: null });
  const { userId } = await auth();
  if (!userId) return json(200, { signedIn: false, paid: false, plan: null });
  const plan = planFrom((await currentUser())?.publicMetadata);
  return json(200, { signedIn: true, paid: isPaid(plan), plan });
}
