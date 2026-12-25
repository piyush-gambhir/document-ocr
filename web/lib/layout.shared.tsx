import type { BaseLayoutProps } from "fumadocs-ui/layouts/shared";

import { Wordmark } from "@/components/wordmark";
import { site } from "@/lib/site";

export function baseOptions(): BaseLayoutProps {
  return {
    nav: { title: <Wordmark /> },
    githubUrl: site.repository,
    links: [{ text: site.action.label, url: site.action.href }],
  };
}
