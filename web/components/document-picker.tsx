"use client";

import { FlaskConical } from "lucide-react";
import { useState } from "react";

import { DOCUMENT_GROUPS } from "@/lib/documents";
import { cn } from "@/lib/utils";

const documents = DOCUMENT_GROUPS.flatMap((group) =>
  group.documents.map((document) => ({ ...document, group: group.title })),
);

/** Every document it knows. Pick one to see which fields come back and what is checked. */
export function DocumentPicker() {
  const [active, setActive] = useState(documents[0].name);

  return (
    <div className="grid gap-3 rounded-3xl bg-tint p-3 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
      <div className="grid content-center gap-6 p-2 sm:p-5">
        {DOCUMENT_GROUPS.map(({ title, documents }) => (
          <div key={title} role="group" aria-label={title}>
            <h3 className="mb-2.5 text-lg font-semibold">{title}</h3>
            <div className="flex flex-wrap gap-1.5">
              {documents.map(({ name, experimental }) => (
                <button
                  key={name}
                  type="button"
                  aria-pressed={name === active}
                  onClick={() => setActive(name)}
                  className="flex min-h-11 items-center gap-2 rounded-xl bg-page px-3.5 text-left text-[0.9375rem] font-medium transition-colors hover:bg-lift aria-pressed:bg-accent aria-pressed:text-on-accent"
                >
                  {name}
                  {experimental ? (
                    <>
                      <FlaskConical
                        aria-hidden="true"
                        className="size-3.5 shrink-0"
                      />
                      <span className="sr-only">Experimental</span>
                    </>
                  ) : null}
                </button>
              ))}
            </div>
          </div>
        ))}
        <p className="flex gap-2 text-sm leading-relaxed text-soft">
          <FlaskConical aria-hidden="true" className="mt-1 size-3.5 shrink-0" />
          Experimental: the reader works on test data, but its accuracy on real
          documents has not been measured.
        </p>
      </div>

      {/* The cards share one cell, so picking another never moves the page. On a tall phone they stay in view above the list. A short screen has no room for both. */}
      <div
        aria-live="polite"
        className="grid rounded-2xl bg-highlight text-on-accent max-lg:self-start max-lg:[@media(min-height:40rem)]:sticky max-lg:[@media(min-height:40rem)]:top-[4.75rem] max-lg:[@media(min-height:40rem)]:z-10 max-lg:[@media(min-height:40rem)]:order-first"
      >
        {documents.map(({ name, group, fields, check, experimental }) => (
          <div
            key={name}
            className={cn(
              "flex flex-col p-5 [grid-area:1/1] sm:p-8",
              name === active ? "appear" : "invisible",
            )}
          >
            <p className="flex justify-between gap-4 font-medium">
              <span>{group}</span>
              {experimental ? <span>Experimental</span> : null}
            </p>
            <h4 className="mt-2 text-4xl leading-none font-semibold tracking-[-0.045em] text-balance sm:text-5xl">
              {name}
            </h4>
            <p className="mt-4 mb-5 text-lg lg:mt-6 lg:mb-8 leading-snug">
              {fields}
            </p>
            <p className="mt-auto rounded-xl bg-on-accent px-4 py-3 font-mono text-sm text-highlight">
              {check === "None" ? "No check" : `Checked: ${check}`}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
