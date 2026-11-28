import { setRequestLocale } from "next-intl/server";
import BillingSuccess from "@/components/BillingSuccess";
import Nav from "@/components/Nav";

export default async function BillingSuccessPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  return (
    <>
      <Nav />
      <main className="authpage">
        <BillingSuccess />
      </main>
    </>
  );
}
