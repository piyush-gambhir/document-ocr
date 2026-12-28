"use client";

import { useState } from "react";
import { asset } from "@/lib/asset";
import { cn } from "@/lib/utils";

type Box = [x: number, y: number, width: number, height: number];
// Coordinates in the State Department's 800 × 1090 specimen spread.
const zone = (row: number, start: number, count: number): Box => [
  62 + start * 15.5,
  951 + row * 44,
  count * 15.5,
  25,
];
const fields: { label: string; value: string; boxes: Box[] }[] = [
  {
    label: "Surname",
    value: "TRAVELER",
    boxes: [[245, 662, 104, 23], zone(0, 5, 8)],
  },
  {
    label: "Given name",
    value: "HAPPY",
    boxes: [[245, 697, 69, 22], zone(0, 15, 5)],
  },
  {
    label: "Passport number",
    value: "E00007734",
    boxes: [[522, 614, 139, 29], zone(1, 0, 9)],
  },
  {
    label: "Date of birth",
    value: "05 Feb 1965",
    boxes: [[284, 765, 123, 23], zone(1, 13, 6)],
  },
  { label: "Issued", value: "15 Oct 2020", boxes: [[284, 861, 122, 22]] },
  {
    label: "Expires",
    value: "14 Oct 2030",
    boxes: [[284, 894, 122, 22], zone(1, 21, 6)],
  },
  {
    label: "Nationality",
    value: "USA",
    boxes: [[282, 736, 217, 18], zone(1, 10, 3)],
  },
  { label: "Sex", value: "F", boxes: [[285, 797, 16, 22], zone(1, 20, 1)] },
  {
    label: "Place of birth",
    value: "Washington, D.C., U.S.A.",
    boxes: [[285, 829, 259, 22]],
  },
];

/** The specimen's data page. Pick a value to see where it was read, or point at the print. */
export function PassportDemo() {
  const [active, choose] = useState(0);
  const field = fields[active];

  return (
    <figure
      id="demo"
      className="mx-auto grid max-w-[70rem] gap-1 rounded-3xl bg-page p-2 text-left text-ink sm:p-3 md:grid-cols-[1.6fr_1fr] md:gap-3"
    >
      <svg
        viewBox="30 537 749 510"
        role="img"
        aria-label={`U.S. passport specimen with ${field.label.toLowerCase()} highlighted`}
        className="h-auto w-full rounded-xl"
      >
        <image
          href={asset("/us-passport-specimen.jpg")}
          width="800"
          height="1090"
        />
        {[0, 1].map((slot) => {
          const [x, y, width, height] = field.boxes[slot] ?? field.boxes[0];
          return (
            <rect
              key={slot}
              rx="4"
              className="marker"
              style={{
                x: x - 4,
                y: y - 3,
                width: width + 8,
                height: height + 6,
                opacity: field.boxes[slot] ? 1 : 0,
              }}
            />
          );
        })}
        {fields.map(({ boxes, label }, index) =>
          boxes.map(([x, y, width, height]) => (
            <rect
              key={label + y}
              x={x}
              y={y}
              width={width}
              height={height}
              fill="transparent"
              onMouseEnter={() => choose(index)}
              onClick={() => choose(index)}
              className="cursor-pointer"
            />
          )),
        )}
      </svg>

      <div className="flex min-w-0 flex-col justify-between gap-3 p-1 pt-2 md:py-1">
        <div className="grid grid-cols-2 gap-1">
          {fields.map(({ label, value }, index) => (
            <button
              key={label}
              type="button"
              aria-pressed={active === index}
              onFocus={() => choose(index)}
              onMouseEnter={() => choose(index)}
              onClick={() => choose(index)}
              className={cn(
                "group min-w-0 rounded-lg px-3 py-1.5 text-left lg:py-2.5 transition-colors last:col-span-2 aria-pressed:bg-highlight aria-pressed:text-on-accent",
                active !== index && "hover:bg-raised",
              )}
            >
              <span className="block text-[0.8125rem] leading-snug text-soft group-aria-pressed:text-on-accent">
                {label}
              </span>
              <strong className="block text-[1.0625rem] leading-snug font-semibold tracking-[-0.01em]">
                {value}
              </strong>
            </button>
          ))}
        </div>
        <div className="px-3 pb-1 text-[0.8125rem] leading-relaxed text-soft">
          <p aria-live="polite" className="text-ink">
            {field.boxes.length === 2
              ? "Read from the print and the machine-readable zone"
              : "Read from the print only"}
          </p>
          <figcaption>
            U.S. Department of State,{" "}
            <a
              href="https://commons.wikimedia.org/wiki/File:United_States_Next_Generation_Passport_signature_and_biodata_page.jpg"
              className="text-link"
            >
              public passport specimen
            </a>
          </figcaption>
        </div>
      </div>
    </figure>
  );
}
