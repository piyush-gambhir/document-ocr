import Link from "next/link";

import { GithubIcon } from "@/components/github-icon";
import { site } from "@/lib/site";

export function SiteFooter() {
  return (
    <footer className="bg-raised">
      <div className="wrap grid gap-5 py-10 text-[0.9375rem] text-soft">
        <nav aria-label="Footer" className="flex flex-wrap gap-x-7">
          {site.footer.map(({ label, href }) => (
            <Link
              key={label}
              href={href}
              className="inline-flex min-h-11 min-w-11 items-center gap-2 hover:text-ink"
            >
              {label === "GitHub" ? <GithubIcon /> : null}
              {label}
            </Link>
          ))}
        </nav>
        <p className="text-sm">{site.footnote}</p>
      </div>
    </footer>
  );
}
