import type { BaseLayoutProps } from "fumadocs-ui/layouts/shared";

import { Wordmark } from "@/components/wordmark";
import { site } from "@/lib/site";

export function baseOptions(): BaseLayoutProps {
  return {
    themeSwitch: { enabled: false },
    nav: { title: <Wordmark /> },
    githubUrl: site.repository,
    links: [
      {
        text: "Report a problem",
        url: `${site.repository}/issues`,
        external: true,
      },
    ],
  };
}
