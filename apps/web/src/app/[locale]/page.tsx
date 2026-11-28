import { useTranslations } from "next-intl";
import { setRequestLocale } from "next-intl/server";
import { use } from "react";
import ClipForm from "@/components/ClipForm";
import Footer from "@/components/Footer";
import Gallery from "@/components/Gallery";
import Nav from "@/components/Nav";
import StickyBar from "@/components/StickyBar";

type Step = { title: string; body: string };
type Qa = { q: string; a: string };

export default function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = use(params);
  setRequestLocale(locale);
  const t = useTranslations();
  const sources = t.raw("hero.sources") as string[];
  const steps = t.raw("steps.items") as Step[];
  const faq = t.raw("faq.items") as Qa[];

  return (
    <>
      <Nav />
      <main>
        {/* ------------------------------------------------ hero */}
        <section className="hero">
          <div className="hero__bg" aria-hidden="true" />
          <div className="hero__inner">
            <h1 className="display">
              <span>{t("hero.title1")}</span>
              <span>{t("hero.title2")}</span>
            </h1>
            <p className="hero__sub">{t("hero.sub")}</p>
            <div id="hero-form" className="hero__form">
              <ClipForm />
            </div>
            <p className="hero__works">
              <span>{t("hero.worksWith")}</span>
              {sources.map((s) => (
                <span key={s} className="chip">
                  {s}
                </span>
              ))}
              <span className="hero__more">{t("hero.moreSources")}</span>
            </p>
            <p className="hero__fine">{t("hero.fine")}</p>
          </div>
        </section>

        {/* ------------------------------------------------ demo gallery */}
        <section id="demo" className="section">
          <div className="section__head">
            <h2 className="display display--section">{t("gallery.title")}</h2>
            <p>{t("gallery.sub")}</p>
          </div>
          <Gallery />
        </section>

        {/* ------------------------------------------------ features */}
        <section id="features" className="section">
          <div className="section__head">
            <h2 className="display display--section">{t("features.title")}</h2>
            <p>{t("features.sub")}</p>
          </div>
          <div className="bento">
            <article className="bento__card bento__card--wide">
              <div className="mock mock--timeline" aria-hidden="true">
                <span className="mock__label">{t("features.pickedLabel")}</span>
                <div className="mock__wave">
                  {Array.from({ length: 64 }, (_, i) => (
                    <i key={i} style={{ blockSize: `${30 + Math.round(60 * Math.abs(Math.sin(i * 0.7) * Math.cos(i * 0.23)))}%` }} />
                  ))}
                </div>
                <div className="mock__picks">
                  {[8, 27, 46, 71].map((at, i) => (
                    <span key={at} className="mock__pick" style={{ insetInlineStart: `${at}%`, inlineSize: `${10 + (i % 2) * 4}%` }} />
                  ))}
                </div>
              </div>
              <h3>{t("features.detect.title")}</h3>
              <p>{t("features.detect.body")}</p>
            </article>

            <article className="bento__card">
              <div className="mock mock--scores" aria-hidden="true">
                {[94, 88, 81].map((s, i) => (
                  <div key={s} className="mock__row">
                    <span className="mock__dot" />
                    <span className="mock__line" style={{ inlineSize: `${80 - i * 14}%` }} />
                    <span className="mock__score">{s}</span>
                  </div>
                ))}
              </div>
              <h3>{t("features.score.title")}</h3>
              <p>{t("features.score.body")}</p>
            </article>

            <article className="bento__card">
              <div className="mock mock--phone" aria-hidden="true">
                <span className="mock__title">
                  THE REAL <b>REASON</b>
                </span>
                <span className="mock__cap">
                  NOBODY <b>TELLS</b> YOU
                </span>
              </div>
              <h3>{t("features.captions.title")}</h3>
              <p>{t("features.captions.body")}</p>
            </article>

            <article className="bento__card">
              <div className="mock mock--frame" aria-hidden="true">
                <span className="mock__face mock__face--a" />
                <span className="mock__face mock__face--b" />
                <span className="mock__crop">{t("features.speaking")}</span>
              </div>
              <h3>{t("features.frame.title")}</h3>
              <p>{t("features.frame.body")}</p>
            </article>

            <article className="bento__card">
              <div className="mock mock--phone mock--hook" aria-hidden="true">
                <span className="mock__title">
                  20 YEARS OF EXPERIENCE
                  <b>OR ONE YEAR REPEATED?</b>
                </span>
              </div>
              <h3>{t("features.hook.title")}</h3>
              <p>{t("features.hook.body")}</p>
            </article>

            <article className="bento__card bento__card--wide">
              <div className="mock mock--langs" aria-hidden="true">
                <span className="mock__capchip" lang="en">
                  THIS <b>CHANGES</b> EVERYTHING
                </span>
                <span className="mock__capchip" lang="hi-Latn">
                  YAHI <b>ASLI</b> BAAT HAI
                </span>
              </div>
              <h3>{t("features.hinglish.title")}</h3>
              <p>{t("features.hinglish.body")}</p>
            </article>
          </div>
        </section>

        {/* ------------------------------------------------ steps */}
        <section id="how" className="section">
          <div className="section__head">
            <p className="kicker">{t("steps.eyebrow")}</p>
            <h2 className="display display--section">{t("steps.title")}</h2>
          </div>
          <ol className="steps">
            {steps.map((s, i) => (
              <li key={s.title} className="steps__item">
                <span className="steps__num">{String(i + 1).padStart(2, "0")}</span>
                <h3>{s.title}</h3>
                <p>{s.body}</p>
              </li>
            ))}
          </ol>
        </section>

        {/* ------------------------------------------------ faq */}
        <section id="faq" className="section section--narrow">
          <div className="section__head">
            <h2 className="display display--section">{t("faq.title")}</h2>
          </div>
          <div className="faq">
            {faq.map((f) => (
              <details key={f.q} className="faq__item">
                <summary>{f.q}</summary>
                <p>{f.a}</p>
              </details>
            ))}
          </div>
        </section>

        {/* ------------------------------------------------ closing */}
        <section className="section">
          <div className="closing">
            <div className="hero__bg hero__bg--soft" aria-hidden="true" />
            <h2 className="display display--section">{t("close.title")}</h2>
            <p>{t("close.sub")}</p>
            <div id="close-form" className="closing__form">
              <ClipForm variant="bar" />
            </div>
          </div>
        </section>
      </main>
      <Footer />
      <StickyBar />
    </>
  );
}
