import { CopyFallback } from "@/components/docs/copy-fallback";
import { RootProvider } from "fumadocs-ui/provider/next";
import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import type { ReactNode } from "react";

import SearchDialog from "@/components/search-dialog";
import { site } from "@/lib/site";

import "./globals.css";
import "./design.css";

const geist = Geist({
  subsets: ["latin"],
  variable: "--font-geist",
});
const geistMono = Geist_Mono({
  subsets: ["latin"],
  variable: "--font-geist-mono",
});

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
  colorScheme: "light",
  themeColor: "#fbfaf8",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`light ${geist.variable} ${geistMono.variable} font-sans antialiased`}
    >
      <body className="flex min-h-svh flex-col">
        <RootProvider
          search={{ SearchDialog }}
          theme={{ forcedTheme: "light" }}
        >
          {children}
        </RootProvider>
        <CopyFallback />
      </body>
    </html>
  );
}
