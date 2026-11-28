"use client";

import { ArrowLeft, Check, Clock, Sparkles, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { useRouter } from "@/i18n/navigation";
import { readError } from "@/lib/jobs";
import { formatLen } from "./Gallery";

type Mode = "viral" | "topic" | "phrases" | "jokes" | "product";
type Style = "ink" | "glow" | "fire" | "toxic" | "clean";
type Duration = "auto" | "0-30" | "30-60" | "60-120" | "120-180";
type Lang = "auto" | "en" | "hi";
interface Probe {
  title?: string;
  channel?: string;
  thumbnail?: string;
  duration?: number;
}

const MODES: Mode[] = ["viral", "topic", "phrases", "jokes", "product"];
const STYLES: Style[] = ["ink", "glow", "fire", "toxic", "clean"];
const DURATIONS: Duration[] = ["auto", "0-30", "30-60", "60-120", "120-180"];
const LANGS: Lang[] = ["auto", "en", "hi"];

// mm:ss <-> seconds for the timeframe inputs ("10" means 10 minutes, "2:30" means 2 min 30 s).
const toSeconds = (v: string) => {
  const [a, b] = v.split(":");
  const n = b === undefined ? Number(a) * 60 : Number(a) * 60 + Number(b);
  return Number.isFinite(n) ? n : NaN;
};

export default function ConfigureView({ initialUrl }: { initialUrl: string }) {
  const t = useTranslations("configure");
  const router = useRouter();
  const [url, setUrl] = useState(initialUrl);
  const [probe, setProbe] = useState<Probe | null>(null);
  const [probeError, setProbeError] = useState<string | null>(null);
  const [tab, setTab] = useState<"templates" | "custom">("templates");
  const [mode, setMode] = useState<Mode>("viral");
  const [prompt, setPrompt] = useState("");
  const [captions, setCaptions] = useState(true);
  const [style, setStyle] = useState<Style>("ink");
  const [hook, setHook] = useState(true);
  const [reframe, setReframe] = useState(true);
  const [duration, setDuration] = useState<Duration>("auto");
  const [lang, setLang] = useState<Lang>("auto");
  const [range, setRange] = useState<[number, number]>([0, 0]);
  const [rangeText, setRangeText] = useState<[string, string]>(["0:00", "0:00"]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Read the video's details as soon as we have a link.
  useEffect(() => {
    if (!url) return;
    let stop = false;
    setProbe(null);
    setProbeError(null);
    // Instant: thumbnail, title and channel. The full lookup below adds the length a few seconds later.
    fetch("/api/clips/preview", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url }) })
      .then((r) => (r.ok ? r.json() : null))
      .then((p: Probe | null) => !stop && p?.title && setProbe((cur) => cur ?? p))
      .catch(() => {});
    fetch("/api/clips/probe", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url }) })
      .then(async (res) => {
        if (stop) return;
        if (res.status === 401) return router.push("/sign-in");
        if (!res.ok) return setProbeError(t("probeFailed", { reason: await readError(res) }));
        const p: Probe = await res.json();
        setProbe((cur) => ({ ...cur, ...p, thumbnail: cur?.thumbnail ?? p.thumbnail }));
        const total = Math.round(p.duration ?? 0);
        setRange([0, total]);
        setRangeText(["0:00", formatLen(total)]);
      })
      .catch(() => !stop && setProbeError(t("probeFailed", { reason: "network" })));
    return () => {
      stop = true;
    };
  }, [url, router, t]);

  const total = Math.round(probe?.duration ?? 0);

  function setEdge(i: 0 | 1, seconds: number) {
    const next: [number, number] = [...range];
    next[i] = Math.max(0, Math.min(total, seconds));
    if (next[1] - next[0] < 60) return; // at least one minute
    setRange(next);
    setRangeText([formatLen(next[0]), formatLen(next[1])]);
  }

  async function submit() {
    setBusy(true);
    setError(null);
    const fullVideo = range[0] === 0 && range[1] >= total;
    const body = {
      url,
      mode: tab === "custom" && prompt.trim() ? "custom" : mode,
      prompt: tab === "custom" ? prompt.trim() || null : null,
      options: {
        captions,
        caption_style: style,
        hook,
        reframe,
        duration,
        language: lang,
        range: total && !fullVideo ? range : null,
      },
    };
    try {
      const res = await fetch("/api/clips", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      if (res.status === 401) return router.push("/sign-up");
      if (res.status === 402) return router.push("/pricing");
      if (!res.ok) throw new Error(await readError(res));
      const job = await res.json();
      router.push(`/dashboard/videos/${job.id}`);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <div className="cfg">
      <button type="button" className="backlink" onClick={() => router.push("/dashboard")}>
        <ArrowLeft size={16} aria-hidden="true" />
        {t("back")}
      </button>

      <div className="cfg__grid">
        {/* ------------------------------------------------ the video */}
        <aside className="cfg__video">
          <label className="cfg__label" htmlFor="cfg-url">
            {t("source")}
          </label>
          <div className={`cfg__url${probe ? " is-ok" : ""}`}>
            <input id="cfg-url" value={url} onChange={(e) => setUrl(e.target.value.trim())} spellCheck={false} />
            {probe && <Check size={18} aria-hidden="true" />}
          </div>
          <div className="cfg__thumb">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            {probe?.thumbnail && <img src={probe.thumbnail} alt="" />}
            {!probe && !probeError && <span className="cfg__loading">{t("loading")}</span>}
          </div>
          {probeError && (
            <p className="linkbox__error" role="alert">
              {probeError}
            </p>
          )}
          {probe && (
            <div className="cfg__meta">
              <div>
                <p className="cfg__title">{probe.title}</p>
                <p className="cfg__sub">
                  <span>{probe.channel}</span>
                  {total > 0 && <span>{formatLen(total)}</span>}
                </p>
              </div>
              <button type="button" className="btn-round" aria-label={t("back")} onClick={() => router.push("/dashboard")}>
                <X size={16} aria-hidden="true" />
              </button>
            </div>
          )}
        </aside>

        {/* ------------------------------------------------ the options */}
        <div className="cfg__options">
          <section className="cfg__card">
            <h2>{t("clipType")}</h2>
            <p className="cfg__sub">{t("clipTypeSub")}</p>
            <div className="seg" role="tablist">
              {(["templates", "custom"] as const).map((k) => (
                <button key={k} type="button" role="tab" aria-selected={tab === k} className={tab === k ? "is-on" : ""} onClick={() => setTab(k)}>
                  {t(k)}
                </button>
              ))}
            </div>
            {tab === "templates" ? (
              <div className="cfg__modes">
                {MODES.map((m) => (
                  <button key={m} type="button" className={`cfg__mode${mode === m ? " is-on" : ""}`} aria-pressed={mode === m} onClick={() => setMode(m)}>
                    <b>{t(`modes.${m}.0`)}</b>
                    <span>{t(`modes.${m}.1`)}</span>
                  </button>
                ))}
              </div>
            ) : (
              <textarea className="cfg__prompt" rows={3} maxLength={300} value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder={t("customPlaceholder")} />
            )}
          </section>

          <section className="cfg__card">
            <div className="cfg__row">
              <div>
                <h2>{t("captions")}</h2>
                <p className="cfg__sub">{t("captionsSub")}</p>
              </div>
              <Toggle on={captions} onChange={setCaptions} label={t("captions")} />
            </div>
            {captions && (
              <div className="styles">
                {STYLES.map((s) => (
                  <button key={s} type="button" className={`style style--${s}${style === s ? " is-on" : ""}`} aria-pressed={style === s} onClick={() => setStyle(s)}>
                    <span className="style__sample">
                      {s === "clean" ? (
                        <>
                          to get <i>started</i>
                        </>
                      ) : (
                        <>
                          TO GET <i>STARTED</i>
                        </>
                      )}
                    </span>
                    <span className="style__name">{t(`styles.${s}`)}</span>
                  </button>
                ))}
              </div>
            )}
          </section>

          <section className="cfg__card cfg__card--list">
            <div className="cfg__row">
              <div>
                <h2>{t("hook")}</h2>
                <p className="cfg__sub">{t("hookSub")}</p>
              </div>
              <Toggle on={hook} onChange={setHook} label={t("hook")} />
            </div>
            <div className="cfg__row">
              <div>
                <h2>{t("reframe")}</h2>
                <p className="cfg__sub">{t("reframeSub")}</p>
              </div>
              <Toggle on={reframe} onChange={setReframe} label={t("reframe")} />
            </div>
            <div className="cfg__row is-soon">
              <h2>{t("music")}</h2>
              <span className="cfg__soon">{t("soon")}</span>
            </div>
          </section>

          <section className="cfg__card cfg__card--list">
            <div className="cfg__row">
              <h2>{t("duration")}</h2>
              <div className="chips">
                {DURATIONS.map((d) => (
                  <button key={d} type="button" className={duration === d ? "is-on" : ""} aria-pressed={duration === d} onClick={() => setDuration(d)}>
                    {t(`durations.${d}`)}
                  </button>
                ))}
              </div>
            </div>
            <div className="cfg__row">
              <h2>{t("aspect")}</h2>
              <span className="cfg__value">{t("aspectValue")}</span>
            </div>
            <div className="cfg__row">
              <h2>{t("language")}</h2>
              <select className="cfg__select" value={lang} onChange={(e) => setLang(e.target.value as Lang)} aria-label={t("language")}>
                {LANGS.map((l) => (
                  <option key={l} value={l}>
                    {t(`languages.${l}`)}
                  </option>
                ))}
              </select>
            </div>
          </section>

          {total > 60 && (
            <section className="cfg__card">
              <h2>{t("timeframe")}</h2>
              <p className="cfg__sub">{t("timeframeSub")}</p>
              <div className="range">
                <input type="range" min={0} max={total} value={range[0]} onChange={(e) => setEdge(0, Number(e.target.value))} aria-label={t("from")} />
                <input type="range" min={0} max={total} value={range[1]} onChange={(e) => setEdge(1, Number(e.target.value))} aria-label={t("to")} />
              </div>
              <div className="range__inputs">
                {([0, 1] as const).map((i) => (
                  <label key={i}>
                    <span>{i === 0 ? t("from") : t("to")}</span>
                    <span className="range__box">
                      <Clock size={16} aria-hidden="true" />
                      <input
                        value={rangeText[i]}
                        onChange={(e) => setRangeText(i === 0 ? [e.target.value, rangeText[1]] : [rangeText[0], e.target.value])}
                        onBlur={() => {
                          const s = toSeconds(rangeText[i]);
                          if (Number.isFinite(s)) setEdge(i, s);
                          setRangeText([formatLen(range[0]), formatLen(range[1])]);
                        }}
                      />
                    </span>
                  </label>
                ))}
              </div>
              <p className="cfg__note">{t("processing", { len: formatLen(range[1] - range[0]), total: formatLen(total) })}</p>
            </section>
          )}

          <section className="cfg__card cfg__card--list">
            <div className="cfg__row is-soon">
              <h2>{t("splitScreen")}</h2>
              <span className="cfg__soon">{t("soon")}</span>
            </div>
          </section>

          {error && (
            <p className="linkbox__error" role="alert">
              {error}
            </p>
          )}
          <div className="cfg__submit">
            <button type="button" className="btn-primary" disabled={!probe?.title || busy} aria-busy={busy} onClick={submit}>
              <Sparkles size={18} aria-hidden="true" />
              {t("getClips")}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

function Toggle({ on, onChange, label }: { on: boolean; onChange: (v: boolean) => void; label: string }) {
  return <button type="button" role="switch" aria-checked={on} aria-label={label} className={`switch${on ? " is-on" : ""}`} onClick={() => onChange(!on)} />;
}
