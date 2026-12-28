"use client";

import { useId, useState, type KeyboardEvent, type ReactNode } from "react";

export function CodeTabs({
  tabs,
}: {
  tabs: { label: string; content: ReactNode }[];
}) {
  const [active, setActive] = useState(0);
  const id = useId();

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    event.preventDefault();
    const next =
      (active + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) %
      tabs.length;
    setActive(next);
    document.getElementById(`${id}-tab-${next}`)?.focus();
  };

  return (
    <div className="code-panel min-w-0 self-start rounded-3xl bg-tint p-2 sm:p-3">
      <div
        role="tablist"
        aria-label="Language"
        onKeyDown={onKeyDown}
        className="mb-2 flex gap-1 sm:mb-3"
      >
        {tabs.map((tab, index) => (
          <button
            key={tab.label}
            id={`${id}-tab-${index}`}
            type="button"
            role="tab"
            aria-selected={active === index}
            aria-controls={`${id}-panel-${index}`}
            tabIndex={active === index ? 0 : -1}
            onClick={() => setActive(index)}
            className="h-11 flex-1 rounded-lg px-4 text-[0.9375rem] font-medium text-soft hover:text-ink aria-selected:bg-accent aria-selected:text-on-accent sm:flex-none"
          >
            {tab.label}
          </button>
        ))}
      </div>
      {tabs.map((tab, index) => (
        <div
          key={tab.label}
          id={`${id}-panel-${index}`}
          role="tabpanel"
          aria-labelledby={`${id}-tab-${index}`}
          hidden={active !== index}
        >
          {tab.content}
        </div>
      ))}
    </div>
  );
}
