"use client";

import { ChevronLeft, ChevronRight, Download, X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "@/i18n/navigation";
import { API, type Clip, type Job, mediaUrl, type Stage } from "@/lib/jobs";
import { formatLen } from "./Gallery";

const STEPS: Stage[] = ["downloading", "transcribing", "picking", "rendering"];
const POLL_MS = 2000;

export default function JobView({ id }: { id: string }) {
  const t = useTranslations("job");
  const locale = useLocale();
  const [job, setJob] = useState<Job | null>(null);
  const [missing, setMissing] = useState(false);
  const [open, setOpen] = useState<number | null>(null);

  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      try {
        const res = await fetch(`${API}/jobs/${id}`, { cache: "no-store" });
        if (res.status === 404) return setMissing(true);
        if (res.ok) {
          const j: Job = await res.json();
          if (stop) return;
          setJob(j);
          if (j.stage === "done" || j.stage === "failed") return;
        }
      } catch {}
      if (!stop) timer = setTimeout(tick, POLL_MS);
    };
    tick();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [id]);

  if (missing) {
    return (
      <div className="library__empty">
        <h1 className="page__title">{t("notFound")}</h1>
        <Link href="/dashboard#clip-link" className="btn-primary">
          {t("retry")}
        </Link>
      </div>
    );
  }
  if (!job) return null;

  const stage = job.stage;
  const working = stage !== "done" && stage !== "failed";
  const pct = Math.round(job.progress * 100);
  const thumb = job.meta.thumbnail || (job.clips[0] ? mediaUrl(job.id, job.clips[0].thumb) : "");
  const title = job.meta.title || job.meta.filename || "";
  const top = job.clips.reduce((m, c) => Math.max(m, c.score), 0);
  const spoken = job.meta.language;
  const lang = !spoken ? "" : spoken === "hi" ? "Hinglish" : new Intl.DisplayNames([locale === "hi" ? "en" : locale], { type: "language" }).of(spoken);

  return (
    <>
      <Link href="/dashboard/videos" className="backlink">
        <ChevronLeft size={16} aria-hidden="true" />
        {t("back")}
      </Link>

      <header className="jobhead">
        <div className="jobhead__thumb">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          {thumb && <img src={thumb} alt="" />}
        </div>
        <div className="jobhead__body">
          <h1>{title || t(`stages.${stage}`)}</h1>
          <p className="jobhead__meta">
            {job.clips.length > 0 && job.meta.duration ? (
              <span>{t("summary", { n: job.clips.length, len: formatLen(job.meta.duration) })}</span>
            ) : (
              <span>{t(`stages.${stage}`)}</span>
            )}
            {top > 0 && <b>{t("topScore", { score: top })}</b>}
            {lang && <span>{lang}</span>}
          </p>
          {!working && (
            <Link href="/dashboard#clip-link" className="btn-white">
              {t("more")}
              <ChevronRight size={16} aria-hidden="true" />
            </Link>
          )}
        </div>
      </header>

      {stage === "failed" && (
        <p className="job__error" role="alert">
          {job.error}
        </p>
      )}

      {working && (
        <div className="progress" aria-live="polite">
          <ol className="progress__steps">
            {STEPS.map((s, idx) => {
              const cur = STEPS.indexOf(stage as Stage);
              const state = cur > idx ? "done" : cur === idx ? "now" : "next";
              return (
                <li key={s} className={`progress__step is-${state}`}>
                  {t(`stages.${s}`)}
                </li>
              );
            })}
          </ol>
          <div className="bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} aria-label={t("progress", { pct })}>
            <span className="bar__fill" style={{ transform: `scaleX(${pct / 100})` }} />
          </div>
          <p className="progress__count">
            {job.planned > 0 ? t("clipsCount", { done: job.clips.length, total: job.planned }) : t("noneYet")}
          </p>
        </div>
      )}

      {job.clips.length > 0 && (
        <ul className="clips">
          {job.clips.map((c, i) => (
            <li key={c.index}>
              <button type="button" className="clipcard" onClick={() => setOpen(i)}>
                <span className="clipcard__thumb">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={mediaUrl(job.id, c.thumb)} alt="" loading="lazy" />
                  <span className={`scorebadge${c.score < 80 ? " scorebadge--mid" : ""}`}>{c.score}</span>
                  <span className="clipcard__len">{formatLen(c.duration)}</span>
                </span>
                <span className="clipcard__title">{c.title}</span>
              </button>
            </li>
          ))}
        </ul>
      )}

      {open !== null && job.clips[open] && (
        <ClipDialog jobId={job.id} clips={job.clips} index={open} onIndex={setOpen} onClose={() => setOpen(null)} />
      )}
    </>
  );
}

function ClipDialog({
  jobId,
  clips,
  index,
  onIndex,
  onClose,
}: {
  jobId: string;
  clips: Clip[];
  index: number;
  onIndex: (i: number) => void;
  onClose: () => void;
}) {
  const t = useTranslations("job");
  const ref = useRef<HTMLDialogElement>(null);
  const clip = clips[index];

  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
  }, []);

  const go = useCallback((delta: number) => onIndex((index + delta + clips.length) % clips.length), [index, clips.length, onIndex]);
  const fileName = `snipwell-${String(clip.index).padStart(2, "0")}-${clip.title.replace(/[^\p{L}\p{N}]+/gu, "-").slice(0, 40)}.mp4`;

  return (
    <dialog ref={ref} className="clipdialog" onClose={onClose} aria-labelledby="clipdialog-title">
      <div className="clipdialog__video">
        <video key={clip.file} src={mediaUrl(jobId, clip.file)} poster={mediaUrl(jobId, clip.thumb)} controls playsInline preload="metadata" />
      </div>
      <div className="clipdialog__info">
        <div className="clipdialog__top">
          <span className={`scorebadge${clip.score < 80 ? " scorebadge--mid" : ""}`}>{clip.score}</span>
          <span className="clipdialog__count">{t("clipOf", { n: index + 1, total: clips.length })}</span>
          <button type="button" className="btn-round clipdialog__close" aria-label={t("close")} onClick={() => ref.current?.close()}>
            <X size={16} aria-hidden="true" />
          </button>
        </div>
        <h2 id="clipdialog-title">{clip.title}</h2>
        <p className="clipdialog__label">{t("transcript")}</p>
        <div className="clipdialog__text">
          <p>{clip.transcript}</p>
          {clip.reason && (
            <p className="clipdialog__why">
              <b>{t("why")}: </b>
              {clip.reason}
            </p>
          )}
        </div>
        <div className="clipdialog__actions">
          <button type="button" className="btn-round" aria-label={t("prev")} onClick={() => go(-1)} disabled={clips.length < 2}>
            <ChevronLeft size={16} aria-hidden="true" />
          </button>
          <button type="button" className="btn-round" aria-label={t("next")} onClick={() => go(1)} disabled={clips.length < 2}>
            <ChevronRight size={16} aria-hidden="true" />
          </button>
          <a className="btn-white" href={mediaUrl(jobId, clip.file)} download={fileName}>
            <Download size={16} aria-hidden="true" />
            {t("download")}
          </a>
        </div>
      </div>
    </dialog>
  );
}
