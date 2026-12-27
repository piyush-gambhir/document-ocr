"use client";

import { useEffect, useState } from "react";

/** Fumadocs uses the async clipboard, unavailable on plain HTTP self-hosts. */
export function CopyFallback() {
  const [message, setMessage] = useState("");
  useEffect(() => {
    if (navigator.clipboard) return;
    let timer: number;
    function copy(event: MouseEvent) {
      if (!(event.target instanceof Element)) return;
      const button = event.target.closest("button[aria-live=polite]");
      if (!button) return;
      const pre = button.closest("figure")?.querySelector("pre");
      const heading = button.closest("h2[id],h3[id],h4[id],h5[id],h6[id]");
      if (!pre && !heading) return;
      event.stopPropagation();
      event.preventDefault();
      const url = new URL(location.href);
      if (heading) url.hash = heading.id;
      const clone = pre?.cloneNode(true) as HTMLElement | undefined;
      clone
        ?.querySelectorAll(".nd-copy-ignore")
        .forEach((node) => node.replaceWith("\n"));
      const field = document.createElement("textarea");
      field.value = clone?.textContent ?? url.href;
      field.style.cssText =
        "position:fixed;top:0;left:0;opacity:0;pointer-events:none";
      document.body.append(field);
      field.select();
      let copied = false;
      try {
        copied = document.execCommand("copy");
      } catch {
        /* Browser may restrict copying. */
      }
      field.remove();
      if (button instanceof HTMLElement) button.focus({ preventScroll: true });
      if (!copied && pre) window.getSelection()?.selectAllChildren(pre);
      setMessage(
        copied
          ? pre
            ? "Code copied"
            : "Link copied"
          : pre
            ? "Code selected. Use Copy."
            : "Use the heading link to copy its address.",
      );
      clearTimeout(timer);
      timer = window.setTimeout(() => setMessage(""), 2200);
    }
    document.addEventListener("click", copy, true);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("click", copy, true);
    };
  }, []);
  return (
    <div
      role="status"
      className="pointer-events-none fixed inset-x-0 bottom-5 z-50 flex justify-center"
    >
      {message && (
        <span className="rounded-xl bg-neutral-900 px-4 py-3 text-sm text-white motion-safe:animate-in motion-safe:fade-in">
          {message}
        </span>
      )}
    </div>
  );
}
