import type { BaseLayoutProps } from "fumadocs-ui/layouts/shared";

import { SiteMark } from "@/components/site-mark";
import { ThemeToggle } from "@/components/theme-toggle";
import { site } from "@/lib/site";

export function baseOptions(): BaseLayoutProps {
  return {
    slots: { themeSwitch: ThemeToggle },
    nav: {
      title: (
        <span className="flex items-center gap-2.5 text-[1.0625rem] font-semibold tracking-[-0.01em]">
          <SiteMark />
          {site.title}
        </span>
      ),
    },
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
