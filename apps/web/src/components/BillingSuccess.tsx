"use client";

import { useUser } from "@clerk/nextjs";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Link } from "@/i18n/navigation";

// Dodo sends people back here before (or just after) its webhook lands; wait for the plan to show up.
export default function BillingSuccess() {
  const t = useTranslations("billing");
  const { user } = useUser();
  const [state, setState] = useState<"waiting" | "done" | "slow">("waiting");

  useEffect(() => {
    let stop = false;
    let tries = 0;
    const check = async () => {
      tries += 1;
      const res = await fetch("/api/me/plan", { cache: "no-store" }).catch(() => null);
      const body = res?.ok ? await res.json() : null;
      if (stop) return;
      if (body?.paid) {
        await user?.reload(); // refresh the session's copy of publicMetadata
        setState("done");
        return;
      }
      if (tries > 30) setState("slow");
      setTimeout(check, 2000);
    };
    check();
    return () => {
      stop = true;
    };
  }, [user]);

  return (
    <div className="notice notice--center" aria-live="polite">
      {state === "done" ? (
        <>
          <h1 className="page__title">{t("done")}</h1>
          <p>{t("doneBody")}</p>
          <Link href="/dashboard" className="btn-primary">
            {t("start")}
          </Link>
        </>
      ) : (
        <>
          <h1 className="page__title">{t("waiting")}</h1>
          <p>{state === "slow" ? t("slow") : t("waitingBody")}</p>
        </>
      )}
    </div>
  );
}
