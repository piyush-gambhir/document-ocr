"use client";

import { Check } from "lucide-react";
import { useState } from "react";

import { asset } from "@/lib/asset";
import { cn } from "@/lib/utils";

type Box = [x: number, y: number, width: number, height: number];

/**
 * Boxes on the fictional specimen, 1640 x 1196, placed where the review page finds each value.
 * A value in the machine-readable zone covers that whole line, not just its own letters. The
 * birth date has no box on the print: core/evidence.py looks for digits, not "12 AUG 1974".
 */
const lines: Box[] = [
  [128, 976, 1386, 48],
  [128, 1042, 1386, 48],
];
const fields: { name: string; value: string; box?: Box; line?: number }[] = [
  { name: "surname", value: "ERIKSSON", box: [492, 350, 176, 44], line: 0 },
  {
    name: "givenNames",
    value: "ANNA MARIA",
    box: [492, 450, 218, 44],
    line: 0,
  },
  {
    name: "passportNumber",
    value: "L898902C3",
    box: [822, 250, 198, 44],
    line: 1,
  },
  {
    name: "dateOfBirth",
    value: "1974-08-12",
    line: 1,
  },
  { name: "placeOfBirth", value: "ZENITH", box: [492, 750, 134, 44] },
];

/** What "Redact checked fields" does on the review page, on a passport that does not exist. */
export function RedactDemo() {
  const [checked, setChecked] = useState(["passportNumber", "dateOfBirth"]);
  const covered = fields.filter(({ name }) => checked.includes(name));
  const boxes = [
    ...covered.flatMap(({ name, box }) => (box ? [{ key: name, box }] : [])),
    ...lines
      .map((box, line) => ({ key: `line-${line}`, box, line }))
      .filter(({ line }) => covered.some((field) => field.line === line)),
  ];

  return (
    <div className="grid gap-3 rounded-3xl bg-tint p-2 sm:p-3 lg:grid-cols-[1.6fr_1fr]">
      <svg
        viewBox="70 70 1500 1056"
        role="img"
        aria-label={`Fictional passport with ${covered.length ? covered.map(({ name }) => name).join(", ") : "nothing"} blacked out`}
        className="h-auto w-full rounded-2xl"
      >
        <image
          href={asset("/specimen-passport.png")}
          width="1640"
          height="1196"
        />
        {boxes.map(({ key, box: [x, y, width, height] }) => (
          <rect
            key={key}
            x={x}
            y={y}
            width={width}
            height={height}
            className="redaction"
          />
        ))}
      </svg>

      <div className="flex min-w-0 flex-col justify-between gap-5 rounded-2xl bg-page p-3 sm:p-5">
        <div
          role="group"
          aria-label="Fields to black out"
          className="grid gap-1"
        >
          {fields.map(({ name, value }) => {
            const on = checked.includes(name);
            return (
              <button
                key={name}
                type="button"
                role="checkbox"
                aria-checked={on}
                onClick={() =>
                  setChecked(
                    on
                      ? checked.filter((other) => other !== name)
                      : [...checked, name],
                  )
                }
                className="flex min-h-14 items-center gap-3.5 rounded-xl px-3 text-left hover:bg-raised"
              >
                <span
                  className={cn(
                    "grid size-6 shrink-0 place-items-center rounded-md",
                    on ? "bg-accent text-on-accent" : "bg-lift",
                  )}
                >
                  {on ? <Check className="size-4" /> : null}
                </span>
                <span className="min-w-0">
                  <span className="block font-mono text-[0.8125rem] text-soft">
                    {name}
                  </span>
                  <span className="block font-semibold">{value}</span>
                </span>
              </button>
            );
          })}
        </div>
        <p className="px-3 text-sm leading-relaxed text-soft">
          Boxes go where a checked value was found. In the machine-readable
          lines that is the whole line, with everything on it. A date printed in
          words, like 12 AUG 1974, can stay visible, and so does the photo. Look
          at the image before you share it.
        </p>
      </div>
    </div>
  );
}
