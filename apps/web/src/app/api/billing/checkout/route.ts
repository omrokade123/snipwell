import { auth, currentUser } from "@clerk/nextjs/server";
import { APP_URL, clerkReady, dodo, dodoReady, json } from "@/lib/server";

// Start a Dodo checkout for one subscription product. The Clerk user id rides along as
// metadata so the webhook knows whose plan to switch on.
export async function POST(req: Request) {
  if (!clerkReady) return json(503, { detail: "Sign-in isn't configured yet." });
  if (!dodoReady) return json(503, { detail: "Payments aren't configured yet." });
  const { userId } = await auth();
  if (!userId) return json(401, { detail: "Sign in first", code: "signin" });

  const { product_id, locale } = (await req.json().catch(() => ({}))) as { product_id?: string; locale?: string };
  if (!product_id || !/^[\w-]{3,64}$/.test(product_id)) return json(400, { detail: "Pick a plan" });

  // Only real subscription products from our own Dodo account can be bought.
  const client = dodo();
  const product = await client.products.retrieve(product_id).catch(() => null);
  if (!product || !product.is_recurring) return json(400, { detail: "That plan doesn't exist" });

  const user = await currentUser();
  const email = user?.primaryEmailAddress?.emailAddress;
  if (!email) return json(400, { detail: "Your account has no email address" });

  const prefix = locale === "hi" ? "/hi" : "";
  const session = await client.checkoutSessions.create({
    product_cart: [{ product_id, quantity: 1 }],
    customer: { email, name: user?.fullName || email.split("@")[0] },
    metadata: { clerk_user_id: userId },
    return_url: `${APP_URL}${prefix}/billing/success`,
  });
  return json(200, { checkout_url: session.checkout_url });
}
