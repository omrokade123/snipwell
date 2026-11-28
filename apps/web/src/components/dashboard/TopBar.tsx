"use client";

import { ChevronRight } from "lucide-react";
import { useTranslations } from "next-intl";
import { Link, usePathname } from "@/i18n/navigation";
import LocaleSwitcher from "../LocaleSwitcher";

export default function TopBar() {
  const t = useTranslations("dash");
  const path = usePathname();
  const crumb = path.startsWith("/dashboard/new") ? "Configure" : path.startsWith("/dashboard/videos") ? t("allClips") : path.startsWith("/dashboard/settings") ? t("settings") : t("home");
  return (
    <header className="apptop">
      <nav className="apptop__crumbs" aria-label="Breadcrumb">
        <Link href="/dashboard">{t("crumbHome")}</Link>
        <ChevronRight size={14} aria-hidden="true" />
        <span aria-current="page">{crumb}</span>
      </nav>
      <div className="apptop__right">
        <LocaleSwitcher label="Language" />
        {process.env.NEXT_PUBLIC_BILLING_ENABLED !== "true" && <span className="apptop__badge">{t("free")}</span>}
      </div>
    </header>
  );
}
