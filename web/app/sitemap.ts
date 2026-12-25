import type { MetadataRoute } from "next";

import { site } from "@/lib/site";
import { source } from "@/lib/source";

export const dynamic = "force-static";

export default function sitemap(): MetadataRoute.Sitemap {
  const paths = ["/", ...source.getPages().map(({ url }) => url)];
  return paths.map((path) => ({
    url: `${site.url}${path === "/" ? "" : path}/`,
  }));
}
