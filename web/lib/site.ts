import type { SearchLink } from "fumadocs-ui/contexts/search";

const repository = "https://github.com/piyush-gambhir/document-ocr";

export const site = {
  url: process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3000",
  name: "document-ocr",
  title: "Document OCR",
  repository,
  accent: "oklch(0.76 0.15 328)",
  /** The one bright colour that plays against the accent. It must carry dark text. */
  highlight: "oklch(0.9 0.17 98)",
  footnote: "Open source under the MIT license. Beta software.",
  install: "npm install document-ocr",
  footer: [
    { label: "Quickstart", href: "/docs/quickstart" },
    { label: "API reference", href: "/docs/api-reference" },
    { label: "Privacy", href: "/docs/privacy" },
    { label: "GitHub", href: repository },
  ],
  /** What the search box offers before anything is typed. */
  quickLinks: [
    ["Quickstart", "/docs/quickstart"],
    ["Supported documents", "/docs/documents"],
    ["Results", "/docs/results"],
    ["Privacy", "/docs/privacy"],
    ["API reference", "/docs/api-reference"],
    ["Deployment", "/docs/deployment"],
  ] as SearchLink[],
};
