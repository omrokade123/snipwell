import { clerkMiddleware, createRouteMatcher } from "@clerk/nextjs/server";
import createMiddleware from "next-intl/middleware";
import { NextResponse, type NextRequest } from "next/server";
import { routing } from "./i18n/routing";

const intl = createMiddleware(routing);
const isApi = (req: NextRequest) => req.nextUrl.pathname.startsWith("/api");
// Pages that only make sense signed in. Clip creation itself is guarded in the API routes.
const isPrivatePage = createRouteMatcher(["/dashboard(.*)", "/:locale/dashboard(.*)", "/billing(.*)", "/:locale/billing(.*)"]);

const clerkReady = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY && process.env.CLERK_SECRET_KEY);

export default clerkReady
  ? clerkMiddleware(async (auth, req) => {
      if (isApi(req)) return NextResponse.next();
      if (isPrivatePage(req)) await auth.protect();
      // Signed-in people never see the marketing page; their home is the dashboard.
      const landing = req.nextUrl.pathname.match(/^\/(en|hi)?\/?$/);
      if (landing && (await auth()).userId) {
        const prefix = landing[1] === "hi" ? "/hi" : "";
        return NextResponse.redirect(new URL(`${prefix}/dashboard`, req.url));
      }
      return intl(req);
    })
  : (req: NextRequest) => (isApi(req) ? NextResponse.next() : intl(req));

export const config = {
  matcher: ["/((?!_next|_vercel|.*\\..*).*)", "/(api|trpc)(.*)"],
};
