import { UserProfile } from "@clerk/nextjs";
import { setRequestLocale } from "next-intl/server";

export default async function SettingsPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  return (
    <div className="dash dash--center">
      <UserProfile routing="path" path={`${locale === "hi" ? "/hi" : ""}/dashboard/settings`} />
    </div>
  );
}
