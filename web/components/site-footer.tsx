import Link from "next/link";

import { Wordmark } from "@/components/wordmark";
import { site } from "@/lib/site";

const linkClass =
  "focus-ring flex min-h-9 items-center rounded-md text-sm text-muted-foreground transition-colors hover:text-foreground";

export function SiteFooter() {
  return (
    <footer className="border-t">
      <div className="site-container flex flex-col gap-8 py-10 md:flex-row md:items-start md:justify-between">
        <div>
          <Wordmark />
          <p className="mt-3 text-sm text-muted-foreground">{site.footnote}</p>
        </div>
        <nav aria-label="Footer" className="flex flex-wrap gap-x-6">
          {site.footer.map(({ label, href }) =>
            href.startsWith("/") && href !== site.action.href ? (
              <Link key={label} href={href} className={linkClass}>
                {label}
              </Link>
            ) : (
              <a key={label} href={href} className={linkClass}>
                {label}
              </a>
            ),
          )}
        </nav>
      </div>
    </footer>
  );
}
