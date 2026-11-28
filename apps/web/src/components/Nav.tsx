import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import AuthButtons from "./AuthButtons";
import LocaleSwitcher from "./LocaleSwitcher";

export function Wordmark() {
  return (
    <>
      <span className="brandmark" aria-hidden="true">
        <span />
      </span>
      Snipwell
    </>
  );
}

export default function Nav() {
  const t = useTranslations("nav");
  return (
    <header className="topbar">
      <div className="topbar__inner">
        <Link href="/" className="wordmark" aria-label={t("home")}>
          <Wordmark />
        </Link>
        <nav className="topbar__links" aria-label="Primary">
          <Link href="/#how">{t("how")}</Link>
          <Link href="/#demo">{t("demo")}</Link>
          {process.env.NEXT_PUBLIC_BILLING_ENABLED === "true" && <Link href="/pricing">{t("pricing")}</Link>}
          <Link href="/#faq">{t("faq")}</Link>
        </nav>
        <div className="topbar__right">
          <LocaleSwitcher label={t("language")} />
          <AuthButtons />
        </div>
      </div>
    </header>
  );
}
