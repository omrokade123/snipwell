import { auth, currentUser } from "@clerk/nextjs/server";
import { getTranslations, setRequestLocale } from "next-intl/server";
import Footer from "@/components/Footer";
import Nav from "@/components/Nav";
import PlanButton, { ManageBilling } from "@/components/PlanButton";
import { isPaid, planFrom } from "@/lib/plan";
import { clerkReady, dodo, dodoReady } from "@/lib/server";

export const dynamic = "force-dynamic";

interface PlanCard {
  id: string;
  name: string;
  description: string;
  price: string;
  amount: number;
  every: string;
}

export default async function PricingPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("pricing");

  // Plans come from Dodo itself (recurring products), so prices are never hard-coded here.
  let plans: PlanCard[] = [];
  let loadError = false;
  if (dodoReady) {
    try {
      for await (const p of dodo().products.list()) {
        if (!p.is_recurring) continue;
        const detail = p.price_detail as { payment_frequency_interval?: string; payment_frequency_count?: number; price?: number; currency?: string } | null;
        const amount = (detail?.price ?? p.price ?? 0) / 100;
        const currency = detail?.currency ?? p.currency ?? "USD";
        const interval = detail?.payment_frequency_interval ?? "Month";
        const count = detail?.payment_frequency_count ?? 1;
        const unit = t(`per.${interval}` as "per.Month");
        plans.push({
          id: p.product_id,
          name: p.name ?? "Plan",
          amount,
          description: p.description ?? "",
          price: new Intl.NumberFormat(locale === "hi" ? "en-IN" : "en", { style: "currency", currency, maximumFractionDigits: amount % 1 ? 2 : 0 }).format(amount),
          every: count > 1 ? t("everyN", { n: count, interval: unit }) : t("every", { interval: unit }),
        });
      }
      plans = plans.sort((a, b) => a.amount - b.amount);
    } catch (e) {
      console.error("[pricing] could not load Dodo products", e);
      loadError = true;
    }
  }

  let signedIn = false;
  let plan = null;
  if (clerkReady) {
    const { userId } = await auth();
    signedIn = Boolean(userId);
    if (userId) plan = planFrom((await currentUser())?.publicMetadata);
  }

  return (
    <>
      <Nav />
      <main className="page pricing">
        <div className="section__head">
          <h1 className="display display--section">{t("title")}</h1>
          <p>{t("sub")}</p>
        </div>

        {plan && plan.status !== "active" && <p className="notice">{t("needsAction", { status: plan.status })}</p>}

        {!dodoReady || loadError ? (
          <p className="notice">{t("notConfigured")}</p>
        ) : plans.length === 0 ? (
          <p className="notice">{t("none")}</p>
        ) : (
          <ul className="plans">
            {plans.map((p) => {
              const mine = plan?.product_id === p.id && isPaid(plan);
              return (
                <li key={p.id} className={`plan${mine ? " plan--current" : ""}`}>
                  <h2>{p.name}</h2>
                  <p className="plan__price">
                    {p.price} <span>{p.every}</span>
                  </p>
                  {p.description && <p className="plan__desc">{p.description}</p>}
                  {mine ? (
                    <span className="plan__badge">{t("current")}</span>
                  ) : (
                    <PlanButton productId={p.id} label={signedIn ? t("choose", { name: p.name }) : t("signin")} signedIn={signedIn} />
                  )}
                </li>
              );
            })}
          </ul>
        )}

        {plan?.customer_id && <ManageBilling label={t("manage")} />}
      </main>
      <Footer />
    </>
  );
}
