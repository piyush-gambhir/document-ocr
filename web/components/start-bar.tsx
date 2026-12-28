import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { CopyButton } from "@/components/copy-button";
import { site } from "@/lib/site";

/** The first step: the install command, and the guide that goes with it. */
export function StartBar() {
  return (
    <div className="flex w-full max-w-[34rem] flex-wrap items-center gap-2 rounded-2xl bg-page p-2 text-ink">
      <div className="flex min-w-0 flex-1 items-center pl-3 whitespace-nowrap sm:pl-4">
        <code className="flex-1 text-left font-mono text-sm sm:text-[0.9375rem]">
          {site.install}
        </code>
        <CopyButton text={site.install} label="Copy install command" />
      </div>
      <Link
        href="/docs/quickstart"
        className="flex h-12 items-center justify-center gap-2.5 rounded-lg bg-ink px-6 font-semibold whitespace-nowrap text-page hover:bg-highlight hover:text-on-accent max-[26rem]:w-full"
      >
        Get started <ArrowRight className="size-4" />
      </Link>
    </div>
  );
}
