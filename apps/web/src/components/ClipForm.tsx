"use client";

import { ChevronRight, Link2, Upload } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useId, useRef, useState } from "react";
import { useRouter } from "@/i18n/navigation";
import { ALLOWED_UPLOADS, MAX_UPLOAD_BYTES, readError } from "@/lib/jobs";

export const CLIP_LINK_ID = "clip-link";

export function focusClipLink() {
  const el = document.getElementById(CLIP_LINK_ID) as HTMLInputElement | null;
  if (!el) return false;
  el.scrollIntoView({ behavior: "smooth", block: "center" });
  el.focus({ preventScroll: true });
  return true;
}

type Busy = null | "link" | { upload: number };

export default function ClipForm({ variant = "hero", submitLabel }: { variant?: "hero" | "bar" | "card"; submitLabel?: string }) {
  const t = useTranslations("hero");
  const router = useRouter();
  const ids = { url: useId(), focus: useId(), hint: useId(), err: useId() };
  const fileRef = useRef<HTMLInputElement>(null);
  const [url, setUrl] = useState("");
  const [focus, setFocus] = useState("");
  const [showFocus, setShowFocus] = useState(false);
  const [busy, setBusy] = useState<Busy>(null);
  const [error, setError] = useState<string | null>(null);
  const hero = variant === "hero";
  // The dashboard's link box has a stable id so other pages can send people straight to it.
  const inputId = variant === "card" ? CLIP_LINK_ID : ids.url;
  useEffect(() => {
    if (variant === "card" && window.location.hash === `#${CLIP_LINK_ID}`) focusClipLink();
    router.prefetch("/dashboard/new"); // the next step opens instantly
  }, [variant, router]);

  // 401: not signed in, 402: no active plan. Send people where they can fix it.
  function gate(status: number) {
    if (status === 401) {
      router.push("/sign-up");
      return true;
    }
    if (status === 402) {
      router.push("/pricing");
      return true;
    }
    return false;
  }

  const extras = () => (focus.trim() ? { mode: "custom", prompt: focus.trim() } : { mode: "viral" });

  async function submitLink(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    let parsed: URL;
    try {
      parsed = new URL(url.trim());
      if (!/^https?:$/.test(parsed.protocol)) throw new Error();
    } catch {
      setError(t("errors.invalidUrl"));
      return;
    }
    // Next step is the Configure page: clip type, captions, hook, length and timeframe are chosen there.
    setBusy("link");
    router.push(`/dashboard/new?url=${encodeURIComponent(parsed.toString())}`);
  }

  function upload(file: File) {
    setError(null);
    const ext = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
    if (!ALLOWED_UPLOADS.includes(ext)) return setError(t("errors.unsupported"));
    if (file.size > MAX_UPLOAD_BYTES) return setError(t("errors.tooLarge"));

    const form = new FormData();
    form.append("file", file);
    const x = extras();
    form.append("mode", x.mode);
    if ("prompt" in x && x.prompt) form.append("prompt", x.prompt);

    // XHR rather than fetch: it reports upload progress.
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/clips/upload");
    xhr.upload.onprogress = (ev) => ev.lengthComputable && setBusy({ upload: Math.round((ev.loaded / ev.total) * 100) });
    xhr.onload = () => {
      if (gate(xhr.status)) return;
      if (xhr.status >= 200 && xhr.status < 300) {
        router.push(`/dashboard/videos/${JSON.parse(xhr.responseText).id}`);
      } else {
        let reason = `${xhr.status}`;
        try {
          reason = JSON.parse(xhr.responseText).detail ?? reason;
        } catch {}
        setError(xhr.status >= 500 ? t("errors.workerDown") : t("errors.failed", { reason }));
        setBusy(null);
      }
    };
    xhr.onerror = () => {
      setError(t("errors.workerDown"));
      setBusy(null);
    };
    setBusy({ upload: 0 });
    xhr.send(form);
  }

  const disabled = busy !== null;

  return (
    <div className={`linkbox linkbox--${variant}`}>
      {hero && (
        <a href="#demo" className="linkbox__tab">
          {t("explore")}
        </a>
      )}
      <div className="linkbox__row">
        <form className="linkbox__pill" onSubmit={submitLink} noValidate>
          <Link2 className="linkbox__icon" aria-hidden="true" size={18} />
          <label htmlFor={inputId} className="visually-hidden">
            {t("label")}
          </label>
          <input
            id={inputId}
            className="linkbox__input"
            type="url"
            inputMode="url"
            autoComplete="off"
            spellCheck={false}
            placeholder={t("placeholder")}
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            aria-describedby={`${ids.hint}${error ? ` ${ids.err}` : ""}`}
            aria-invalid={Boolean(error)}
            disabled={disabled}
          />
          <button className="btn-primary" type="submit" disabled={disabled} aria-busy={busy === "link"}>
            {busy === "link" ? t("working") : (submitLabel ?? t("generate"))}
            <ChevronRight size={16} aria-hidden="true" />
          </button>
        </form>
        <span className="linkbox__or">{t("or")}</span>
        <button type="button" className="btn-ghost" onClick={() => fileRef.current?.click()} disabled={disabled}>
          <Upload size={18} aria-hidden="true" />
          {busy && typeof busy === "object" ? t("uploading", { pct: busy.upload }) : t("upload")}
        </button>
        <input
          ref={fileRef}
          type="file"
          accept={ALLOWED_UPLOADS.join(",") + ",video/*"}
          className="visually-hidden"
          tabIndex={-1}
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) upload(f);
            e.target.value = "";
          }}
        />
      </div>

      {variant !== "bar" && (
        <div className="linkbox__extra">
          <button type="button" className="linkbox__focusbtn" aria-expanded={showFocus} aria-controls={ids.focus} onClick={() => setShowFocus((v) => !v)}>
            {t("focusToggle")}
          </button>
          {showFocus && (
            <input
              id={ids.focus}
              className="linkbox__focus"
              aria-label={t("focusLabel")}
              maxLength={300}
              placeholder={t("focusPlaceholder")}
              value={focus}
              onChange={(e) => setFocus(e.target.value)}
              disabled={disabled}
            />
          )}
        </div>
      )}
      <p id={ids.hint} className="visually-hidden">
        {t("hint")}
      </p>
      {error && (
        <p id={ids.err} className="linkbox__error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
