import { currentUser } from "@clerk/nextjs/server";
import { getTranslations, setRequestLocale } from "next-intl/server";
import ClipForm from "@/components/ClipForm";
import Gallery from "@/components/Gallery";
import Library from "@/components/Library";
import { Link } from "@/i18n/navigation";

export default async function DashboardHome({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations();
  const user = await currentUser();
  const name = user?.firstName || user?.username || user?.primaryEmailAddress?.emailAddress?.split("@")[0] || "";
  const sources = t.raw("hero.sources") as string[];

  return (
    <div className="dash">
      <section className="dash__start">
        <h1 className="dash__hey">{t("dash.hey", { name })}</h1>
        <div className="dash__card">
          <div className="dash__cardhead">
            <span>{t("dash.noVideo")}</span>
            <a href="#demos">{t("dash.trySample")}</a>
          </div>
          <ClipForm variant="card" submitLabel={t("dash.getClips")} />
          <p className="dash__works">
            <span>{t("hero.worksWith")}</span>
            {sources.map((s) => (
              <span key={s} className="chip">
                {s}
              </span>
            ))}
            <span className="hero__more">{t("hero.moreSources")}</span>
          </p>
        </div>
      </section>

      <section className="dash__section" aria-labelledby="recent">
        <div className="dash__sechead">
          <h2 id="recent">{t("dash.recent")}</h2>
          <Link href="/dashboard/videos">{t("dash.viewAll")}</Link>
        </div>
        <Library limit={4} />
      </section>

      <section id="demos" className="dash__section" aria-labelledby="demos-title">
        <div className="dash__sechead">
          <h2 id="demos-title">
            {t("dash.demoTitle")} <span className="dash__pill">{t("dash.demoTry")}</span>
          </h2>
        </div>
        <p className="dash__sub">{t("dash.demoSub")}</p>
        <Gallery base="/dashboard/videos" />
      </section>
    </div>
  );
}
