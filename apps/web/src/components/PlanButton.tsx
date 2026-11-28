"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { useRouter } from "@/i18n/navigation";
import { readError } from "@/lib/jobs";

export default function PlanButton({ productId, label, signedIn }: { productId: string; label: string; signedIn: boolean }) {
  const t = useTranslations("pricing");
  const locale = useLocale();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function buy() {
    if (!signedIn) return router.push("/sign-up");
    setBusy(true);
    setError(null);
    try {
      const res = await fetch("/api/billing/checkout", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ product_id: productId, locale }),
      });
      if (res.status === 401) return router.push("/sign-in");
      if (!res.ok) throw new Error(await readError(res));
      const { checkout_url } = await res.json();
      window.location.assign(checkout_url);
    } catch (e) {
      setError(t("error", { reason: (e as Error).message }));
      setBusy(false);
    }
  }

  return (
    <>
      <button type="button" className="btn-primary plan__cta" onClick={buy} disabled={busy} aria-busy={busy}>
        {label}
      </button>
      {error && (
        <p className="linkbox__error" role="alert">
          {error}
        </p>
      )}
    </>
  );
}

export function ManageBilling({ label }: { label: string }) {
  const [busy, setBusy] = useState(false);
  return (
    <button
      type="button"
      className="btn-ghost pricing__manage"
      disabled={busy}
      onClick={async () => {
        setBusy(true);
        const res = await fetch("/api/billing/portal", { method: "POST" });
        if (res.ok) window.location.assign((await res.json()).url);
        else setBusy(false);
      }}
    >
      {label}
    </button>
  );
}
