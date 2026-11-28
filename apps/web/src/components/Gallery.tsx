"use client";

import { useLocale, useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Link } from "@/i18n/navigation";
import { API, type Job, mediaUrl } from "@/lib/jobs";

// Showcase: finished videos chosen for the landing page (see /api/worker/showcase on the worker).
export default function Gallery({ base = "/jobs" }: { base?: string }) {
  const t = useTranslations("gallery");
  const locale = useLocale();
  const [jobs, setJobs] = useState<Job[] | null>(null);

  useEffect(() => {
    fetch(`${API}/showcase`, { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : []))
      .then(setJobs)
      .catch(() => setJobs([]));
  }, []);

  if (jobs === null) return <div className="gallery gallery--loading" aria-hidden="true" />;

  if (jobs.length === 0) {
    return (
      <div className="gallery__empty">
        <h3>{t("emptyTitle")}</h3>
        <p>{t("emptyBody")}</p>
      </div>
    );
  }

  return (
    <ul className="gallery">
      {jobs.map((j) => {
        const thumb = j.meta.thumbnail || (j.clips[0] ? mediaUrl(j.id, j.clips[0].thumb) : "");
        const lang = j.meta.language === "hi" ? "Hinglish" : new Intl.DisplayNames([locale === "hi" ? "en" : locale], { type: "language" }).of(j.meta.language || "en");
        return (
          <li key={j.id}>
            <Link href={`${base}/${j.id}`} className="vcard">
              <span className="vcard__thumb">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                {thumb && <img src={thumb} alt="" loading="lazy" />}
                {j.meta.duration ? <span className="vcard__len">{formatLen(j.meta.duration)}</span> : null}
              </span>
              <span className="vcard__title">{j.meta.title || j.meta.filename}</span>
              <span className="vcard__meta">
                <span>{lang}</span>
                <span>{t("clips", { n: j.clips.length })}</span>
              </span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

export function formatLen(seconds: number) {
  const s = Math.round(seconds);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const ss = String(s % 60).padStart(2, "0");
  return h ? `${h * 60 + m}:${ss}` : `${m}:${ss}`;
}
