const configuredBackendUrl =
  process.env.BACKEND_URL ||
  process.env.THELAWALA_API_URL ||
  "http://127.0.0.1:8000";

// Render's fromService host is a bare hostname. Accept both a full URL (local,
// Vercel, custom domains) and a hostname (Render blueprint) so the same build
// works in every environment.
const backendUrl = /^https?:\/\//i.test(configuredBackendUrl)
  ? configuredBackendUrl.replace(/\/+$/, "")
  : `https://${configuredBackendUrl.replace(/\/+$/, "")}`;

/** @type {import('next').NextConfig} */
const nextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  allowedDevOrigins: ["127.0.0.1", "localhost"],
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${backendUrl}/api/:path*`,
      },
      // Keep the public demo's API docs and health reachable through the same
      // origin as the storefront.
      {
        source: "/docs",
        destination: `${backendUrl}/docs`,
      },
      {
        source: "/docs/:path*",
        destination: `${backendUrl}/docs/:path*`,
      },
      {
        source: "/openapi.json",
        destination: `${backendUrl}/openapi.json`,
      },
      {
        source: "/health",
        destination: `${backendUrl}/health`,
      },
    ];
  },
};

export default nextConfig;
