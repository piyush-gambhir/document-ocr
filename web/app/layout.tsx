import { CopyFallback } from "@/components/docs/copy-fallback";
import type { Metadata, Viewport } from "next";
import "@fontsource-variable/instrument-sans";
import "@fontsource-variable/jetbrains-mono";
import type { CSSProperties, ReactNode } from "react";

import { site } from "@/lib/site";
import { themeColor } from "@/lib/theme-color";

import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL(site.url),
  title: {
    default: `${site.name}: ID documents to data`,
    template: `%s | ${site.name}`,
  },
  description:
    "Extract names, numbers and dates from passports and identity documents, on your own machine.",
  alternates: { canonical: "./" },
  openGraph: {
    type: "website",
    siteName: "document-ocr",
    url: "./",
    images: [
      {
        url: "/og.png",
        width: 1200,
        height: 630,
        alt: "Turn ID documents into data",
      },
    ],
  },
  twitter: { card: "summary_large_image", images: ["/og.png"] },
};

export const viewport: Viewport = {
  colorScheme: "dark",
  themeColor: themeColor.dark,
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html
      lang="en"
      // Every page arrives dark. Only the docs may switch, before the first paint.
      className="dark"
      style={
        {
          "--site-accent": site.accent,
          "--site-highlight": site.highlight,
        } as CSSProperties
      }
      suppressHydrationWarning
    >
      <body className="flex min-h-screen flex-col">
        {children}
        <CopyFallback />
      </body>
    </html>
  );
}
