import { setRequestLocale } from "next-intl/server";
import { notFound } from "next/navigation";
import JobView from "@/components/JobView";
import Nav from "@/components/Nav";

export default async function JobPage({ params }: { params: Promise<{ locale: string; id: string }> }) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  if (!/^[a-f0-9]{12}$/.test(id)) notFound();
  return (
    <>
      <Nav />
      <main className="page">
        <JobView id={id} />
      </main>
    </>
  );
}
