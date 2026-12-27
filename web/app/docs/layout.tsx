import {
  BookOpen,
  Braces,
  ClipboardList,
  Files,
  Layers,
  ListChecks,
  Package,
  Rocket,
  ScanText,
  Settings,
  ShieldCheck,
  Target,
  Zap,
} from "lucide-react";
import type { ReactNode } from "react";
import { DocsLayout } from "fumadocs-ui/layouts/docs";
import { source } from "@/lib/source";
import { baseOptions } from "@/lib/layout.shared";

const pageIcons = new Map([
  ["accuracy", Target],
  ["api-reference", Braces],
  ["background-jobs", ListChecks],
  ["configuration", Settings],
  ["deployment", Rocket],
  ["documents", Files],
  ["index", BookOpen],
  ["multiple-pages", Layers],
  ["node-package", Package],
  ["privacy", ShieldCheck],
  ["quickstart", Zap],
  ["results", ClipboardList],
  ["review-and-redact", ScanText],
]);
export default function Layout({ children }: { children: ReactNode }) {
  const tree = source.getPageTree();
  const childrenWithIcons = tree.children.map((item) => {
    if (item.type !== "page" || item.icon) return item;
    const slug = item.url.split("/").filter(Boolean).at(-1);
    const Icon = pageIcons.get(slug === "docs" ? "index" : (slug ?? ""));
    return Icon
      ? {
          ...item,
          icon: <Icon aria-hidden="true" className="size-4 shrink-0" />,
        }
      : item;
  });
  return (
    <DocsLayout
      tree={{ ...tree, children: childrenWithIcons }}
      {...baseOptions()}
    >
      {children}
    </DocsLayout>
  );
}
