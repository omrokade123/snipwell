import { defineRouting } from "next-intl/routing";

// Two languages: English and Hinglish (Hindi written in Roman letters), served at /hi.
export const routing = defineRouting({
  locales: ["en", "hi"],
  defaultLocale: "en",
  localePrefix: "as-needed",
});

// BCP 47 tag for <html lang>: screen readers and search engines read "hi-Latn" as Romanized Hindi.
export const HTML_LANG: Record<string, string> = { en: "en", hi: "hi-Latn" };

export const LOCALE_NAMES: Record<string, string> = {
  en: "English",
  hi: "Hinglish",
};
