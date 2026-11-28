import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { Wordmark } from "./Nav";

export default function Footer() {
  const t = useTranslations();
  return (
    <footer className="footer">
      <div className="footer__inner">
        <div className="footer__brand">
          <Link href="/" className="wordmark">
            <Wordmark />
          </Link>
          <p>{t("footer.tagline")}</p>
        </div>
        <nav className="footer__col" aria-label={t("footer.product")}>
          <h3>{t("footer.product")}</h3>
          <Link href="/#how">{t("nav.how")}</Link>
          <Link href="/#demo">{t("nav.demo")}</Link>
          {process.env.NEXT_PUBLIC_BILLING_ENABLED === "true" && <Link href="/pricing">{t("nav.pricing")}</Link>}
          <Link href="/#faq">{t("nav.faq")}</Link>
        </nav>
        <nav className="footer__col" aria-label={t("footer.company")}>
          <h3>{t("footer.company")}</h3>
          <Link href="/privacy">{t("footer.privacy")}</Link>
          <Link href="/terms">{t("footer.terms")}</Link>
        </nav>
      </div>
      <div className="footer__base">
        <span>{t("footer.rights")}</span>
        <span>{t("footer.photo")}</span>
      </div>
    </footer>
  );
}
