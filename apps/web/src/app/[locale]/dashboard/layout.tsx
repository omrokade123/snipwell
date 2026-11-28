import { setRequestLocale } from "next-intl/server";
import Sidebar from "@/components/dashboard/Sidebar";
import TopBar from "@/components/dashboard/TopBar";

export default async function DashboardLayout({ children, params }: { children: React.ReactNode; params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  return (
    <div className="appshell">
      <Sidebar />
      <div className="appshell__main">
        <TopBar />
        <main className="appshell__content">{children}</main>
      </div>
    </div>
  );
}
