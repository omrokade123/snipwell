import { setRequestLocale } from "next-intl/server";
import { notFound } from "next/navigation";
import JobView from "@/components/JobView";

export default async function DashboardVideo({ params }: { params: Promise<{ locale: string; id: string }> }) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  if (!/^[a-f0-9]{12}$/.test(id)) notFound();
  return (
    <div className="dash">
      <JobView id={id} />
    </div>
  );
}
