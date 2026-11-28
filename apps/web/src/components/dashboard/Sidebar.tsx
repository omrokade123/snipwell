"use client";

import { UserButton, useUser } from "@clerk/nextjs";
import { Building2, CircleHelp, Clapperboard, House, KeyRound, Palette, Send, Settings, Star } from "lucide-react";
import { useTranslations } from "next-intl";
import { Link, usePathname } from "@/i18n/navigation";

type Item = { href: string; label: string; icon: React.ComponentType<{ size?: number }>; soon?: boolean; exact?: boolean };

export default function Sidebar() {
  const t = useTranslations("dash");
  const path = usePathname();
  const { user } = useUser();
  const name = user?.firstName || user?.username || user?.primaryEmailAddress?.emailAddress?.split("@")[0] || "";

  const groups: { title?: string; items: Item[] }[] = [
    { items: [{ href: "/dashboard", label: t("home"), icon: House, exact: true }] },
    {
      title: t("library"),
      items: [
        { href: "/dashboard/videos", label: t("allClips"), icon: Clapperboard },
        { href: "/dashboard/favorites", label: t("favorites"), icon: Star, soon: true },
      ],
    },
    {
      title: t("tools"),
      items: [
        { href: "/dashboard/brand", label: t("brand"), icon: Palette, soon: true },
        { href: "/dashboard/scheduler", label: t("scheduler"), icon: Send, soon: true },
      ],
    },
    {
      items: [
        { href: "/dashboard/api-keys", label: t("apiKeys"), icon: KeyRound, soon: true },
        { href: "/dashboard/settings", label: t("settings"), icon: Settings },
        { href: "mailto:support@snipwell.app", label: t("help"), icon: CircleHelp },
      ],
    },
  ];

  const active = (it: Item) => (it.exact ? path === it.href : path === it.href || path.startsWith(`${it.href}/`));

  return (
    <aside className="sidebar">
      <div className="sidebar__workspace">
        <span className="sidebar__wsicon" aria-hidden="true">
          <Building2 size={18} />
        </span>
        <span className="sidebar__wsname">
          <b>{t("workspace", { name: name || "Snipwell" })}</b>
          <small>{t("owner")}</small>
        </span>
      </div>

      <nav className="sidebar__nav" aria-label="Dashboard">
        {groups.map((g, gi) => (
          <div key={gi} className="sidebar__group">
            {g.title && <p className="sidebar__title">{g.title}</p>}
            {g.items.map((it) => {
              const Icon = it.icon;
              if (it.soon) {
                return (
                  <span key={it.href} className="sidebar__item is-soon" aria-disabled="true">
                    <Icon size={18} />
                    {it.label}
                    <em>{t("soon")}</em>
                  </span>
                );
              }
              const cls = `sidebar__item${active(it) ? " is-active" : ""}`;
              return it.href.startsWith("mailto:") ? (
                <a key={it.href} href={it.href} className={cls}>
                  <Icon size={18} />
                  {it.label}
                </a>
              ) : (
                <Link key={it.href} href={it.href} className={cls} aria-current={active(it) ? "page" : undefined}>
                  <Icon size={18} />
                  {it.label}
                </Link>
              );
            })}
          </div>
        ))}
      </nav>

      <div className="sidebar__user">
        <UserButton />
        <span className="sidebar__username">
          <b>{user?.fullName || name}</b>
          <small>{user?.primaryEmailAddress?.emailAddress}</small>
        </span>
      </div>
    </aside>
  );
}
