const repository = "https://github.com/piyush-gambhir/document-ocr";

export const site = {
  url: process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3000",
  name: "document-ocr",
  repository,
  footnote: "Open source under the MIT license. Beta software.",
  action: { label: "Get started", href: "/docs/quickstart" },
  nav: [
    { label: "Documents", href: "/#documents" },
    { label: "Review", href: "/#review" },
    { label: "Deploy", href: "/#deploy" },
    { label: "Docs", href: "/docs" },
  ],
  footer: [
    { label: "Quickstart", href: "/docs/quickstart" },
    { label: "API reference", href: "/docs/api-reference" },
    { label: "Privacy", href: "/docs/privacy" },
    { label: "GitHub", href: repository },
  ],
};
