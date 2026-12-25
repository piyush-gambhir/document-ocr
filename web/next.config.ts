import { createMDX } from "fumadocs-mdx/next";
import type { NextConfig } from "next";

// Extra hostnames allowed to load dev assets, e.g. a Tailscale or tunnel host.
const allowedDevOrigins = process.env.DEV_ORIGINS?.split(",")
  .map((host) => host.trim())
  .filter(Boolean);

const nextConfig: NextConfig = {
  allowedDevOrigins,
  experimental: { agentUpgrade: "security" },
};

export default createMDX()(nextConfig);
