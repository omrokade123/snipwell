"use client";

import { UserButton, useAuth } from "@clerk/nextjs";
import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";

const clerkOn = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);

function Guest() {
  const t = useTranslations("nav");
  return (
    <>
      <Link href="/sign-in" className="topbar__login">
        {t("login")}
      </Link>
      <Link href="/sign-up" className="btn-primary btn-primary--small">
        {t("signup")}
      </Link>
    </>
  );
}

function ClerkButtons() {
  const t = useTranslations("nav");
  const { isLoaded, isSignedIn } = useAuth();
  if (!isLoaded || !isSignedIn) return <Guest />;
  return (
    <>
      <Link href="/dashboard" className="btn-primary btn-primary--small">
        Dashboard
      </Link>
      <UserButton />
    </>
  );
}

export default function AuthButtons() {
  return clerkOn ? <ClerkButtons /> : <Guest />;
}
