import type { NextConfig } from "next";

const rawBackendUrl =
  process.env.BACKEND_URL ||
  process.env.BACKEND_INTERNAL_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  "http://127.0.0.1:8000";

const cleanBackendUrl = rawBackendUrl.replace(/\/+$/, "");
const targetBase = cleanBackendUrl.endsWith("/api/v1")
  ? cleanBackendUrl
  : `${cleanBackendUrl}/api/v1`;

const nextConfig: NextConfig = {
  output: "standalone",
  async rewrites() {
    return [
      {
        source: "/api/backend/:path*",
        destination: `${targetBase}/:path*`,
      },
    ];
  },
};

export default nextConfig;
