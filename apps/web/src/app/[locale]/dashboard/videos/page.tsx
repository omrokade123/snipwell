import { getTranslations, setRequestLocale } from "next-intl/server";
import Library from "@/components/Library";

export default async function AllVideos({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("dash");
  return (
    <div className="dash">
      <h1 className="dash__hey">{t("allClips")}</h1>
      <Library />
    </div>
  );
}
