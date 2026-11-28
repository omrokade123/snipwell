import { setRequestLocale } from "next-intl/server";
import { redirect } from "next/navigation";
import ConfigureView from "@/components/ConfigureView";

export default async function NewClipsPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{ url?: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const { url } = await searchParams;
  if (!url || !/^https?:\/\//.test(url)) redirect(`${locale === "hi" ? "/hi" : ""}/dashboard`);
  return <ConfigureView initialUrl={url} />;
}
