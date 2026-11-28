"use client";

import { useFormatter, useNow, useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Link } from "@/i18n/navigation";
import { type Job, mediaUrl } from "@/lib/jobs";
import { CLIP_LINK_ID, focusClipLink } from "./ClipForm";
import { formatLen } from "./Gallery";

type Row = Job & { created_at: number };

export default function Library({ limit }: { limit?: number }) {
  const t = useTranslations();
  const format = useFormatter();
  const now = useNow({ updateInterval: 60_000 });
  const [jobs, setJobs] = useState<Row[] | null>(null);
  const [down, setDown] = useState(false);

  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    const load = async () => {
      try {
        const res = await fetch("/api/me/jobs", { cache: "no-store" });
        if (!res.ok) throw new Error();
        const rows: Row[] = await res.json();
        if (stop) return;
        setJobs(rows);
        setDown(false);
        if (rows.some((j) => j.stage !== "done" && j.stage !== "failed")) timer = setTimeout(load, 3000);
      } catch {
        if (!stop) setDown(true);
      }
    };
    load();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, []);

  if (down) return <p className="notice">{t("hero.errors.workerDown")}</p>;
  if (!jobs) return null;
  if (jobs.length === 0) {
    return (
      <div className="library__empty">
        <p>{t("library.empty")}</p>
        <Link
          href={`/dashboard#${CLIP_LINK_ID}`}
          className="btn-primary"
          onClick={(e) => {
            // Already on the dashboard home: just jump to the link box.
            if (focusClipLink()) e.preventDefault();
          }}
        >
          {t("library.start")}
        </Link>
      </div>
    );
  }

  return (
    <ul className="library">
      {(limit ? jobs.slice(0, limit) : jobs).map((j) => {
        const thumb = j.meta.thumbnail || (j.clips[0] ? mediaUrl(j.id, j.clips[0].thumb) : "");
        const name = j.meta.title || j.meta.filename || j.source || j.id;
        return (
          <li key={j.id}>
            <Link href={`/dashboard/videos/${j.id}`} className="vcard">
              <span className="vcard__thumb">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                {thumb ? <img src={thumb} alt="" loading="lazy" /> : <span className="vcard__stage">{t(`job.stages.${j.stage}`)}</span>}
                {j.meta.duration ? <span className="vcard__len">{formatLen(j.meta.duration)}</span> : null}
              </span>
              <span className="vcard__title">{name}</span>
              <span className="vcard__meta">
                <span>{j.stage === "done" || j.clips.length > 0 ? t("library.clips", { n: j.clips.length }) : t(`job.stages.${j.stage}`)}</span>
                <span>{format.relativeTime(new Date(j.created_at * 1000), now)}</span>
              </span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
