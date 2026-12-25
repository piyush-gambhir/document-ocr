import Link from "next/link";

import { SiteHeader } from "@/components/site-header";

export default function NotFound() {
  return (
    <>
      <SiteHeader />
      <main className="flex flex-1 flex-col justify-center py-24">
        <div className="site-container">
        <h1 className="display-2">This page does not exist</h1>
        <p className="lead mt-4">The address may have changed.</p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Link href="/" className="btn btn-primary">
            Go to the home page
          </Link>
          <Link href="/docs" className="btn btn-secondary">
            Read the docs
          </Link>
        </div>
      </div>
      </main>
    </>
  );
}
