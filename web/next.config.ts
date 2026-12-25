import { createMDX } from "fumadocs-mdx/next";
import type { NextConfig } from "next";

// Extra hostnames allowed to load dev assets, e.g. a Tailscale or tunnel host.
const allowedDevOrigins = process.env.DEV_ORIGINS?.split(",")
  .map((host) => host.trim())
  .filter(Boolean);

// Set for the public site: static files, served from a path on a shared domain.
const basePath = process.env.NEXT_PUBLIC_BASE_PATH;
const staticSite: NextConfig = {
  output: "export",
  basePath,
  trailingSlash: true,
  images: { unoptimized: true },
};

const nextConfig: NextConfig = {
  allowedDevOrigins,
  ...(basePath ? staticSite : {}),
  experimental: { agentUpgrade: "security" },
};

export default createMDX()(nextConfig);
