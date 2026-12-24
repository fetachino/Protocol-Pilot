import type { NextConfig } from "next";

// Static export so the app can run on GitHub Pages, S3 or any static host.
// NEXT_PUBLIC_BASE_PATH is set to /Protocol-Pilot for GitHub Pages project sites.
const basePath = process.env.NEXT_PUBLIC_BASE_PATH || "";

const nextConfig: NextConfig = {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  basePath: basePath || undefined,
  assetPrefix: basePath || undefined,
  env: {
    NEXT_PUBLIC_BASE_PATH: basePath,
    NEXT_PUBLIC_DEMO_VIDEO: process.env.NEXT_PUBLIC_DEMO_VIDEO || "demo/protocolpilot-demo.mp4",
  },
};

export default nextConfig;
