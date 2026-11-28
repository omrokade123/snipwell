import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const WORKER_URL = process.env.WORKER_URL ?? "http://127.0.0.1:8787";

const nextConfig: NextConfig = {
  devIndicators: { position: "bottom-left" },
  // The browser talks only to this app; requests to /api/worker/* are proxied to the Python worker.
  // Day 4 replaces this with Supabase (jobs) + R2 (media).
  async rewrites() {
    return [{ source: "/api/worker/:path*", destination: `${WORKER_URL}/:path*` }];
  },
};

export default createNextIntlPlugin("./src/i18n/request.ts")(nextConfig);
