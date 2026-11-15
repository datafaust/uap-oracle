import type { NextConfig } from "next";

const apiBaseUrl = (process.env.API_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

const config: NextConfig = {
  // Forward through Next.js so local FastAPI needs no CORS changes.
  async rewrites() {
    return [
      { source: "/api/search", destination: `${apiBaseUrl}/api/search` },
      { source: "/api/ask", destination: `${apiBaseUrl}/api/ask` },
      { source: "/api/feedback", destination: `${apiBaseUrl}/api/feedback` },
      { source: "/api/assets/:assetId", destination: `${apiBaseUrl}/api/assets/:assetId` },
    ];
  },
  // Local generation can take up to the backend's 120-second socket timeout.
  experimental: { proxyTimeout: 180_000 },
};

export default config;
