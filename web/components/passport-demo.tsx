"use client";

import { useState } from "react";
import { asset } from "@/lib/asset";
import styles from "./passport-demo.module.css";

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
export function PassportDemo() {
  const [active, choose] = useState(0);
  const field = fields[active];
  return (
    <figure id="demo" className={styles.demo}>
      <div className={styles.viewer}>
        <svg
          viewBox="30 537 749 510"
          role="img"
          aria-label={`U.S. passport specimen with ${field.label.toLowerCase()} highlighted`}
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
                fill="#ffca37"
                fillOpacity=".32"
                stroke="#ad4200"
                strokeWidth="2.5"
                style={{
                  x: x - 2,
                  y: y - 2,
                  width: width + 4,
                  height: height + 4,
                  opacity: field.boxes[slot] ? 1 : 0,
                }}
              />
            );
          })}
          {fields.map(({ boxes, label }, i) =>
            boxes.map(([x, y, width, height]) => (
              <rect
                key={label + y}
                x={x}
                y={y}
                width={width}
                height={height}
                fill="transparent"
                onMouseEnter={() => choose(i)}
                onClick={() => choose(i)}
                className="cursor-pointer"
              />
            )),
          )}
        </svg>
        <div className={styles.panel}>
          <h2>Passport fields</h2>
          <p>Choose a value to find it on the scan.</p>
          <div className={styles.values}>
            {fields.map(({ label, value }, i) => (
              <button
                key={label}
                type="button"
                aria-pressed={active === i}
                onFocus={() => choose(i)}
                onMouseEnter={() => choose(i)}
                onClick={() => choose(i)}
              >
                <span>{label}</span>
                <strong>{value}</strong>
              </button>
            ))}
          </div>
          <p aria-live="polite">
            {field.boxes.length === 2
              ? "Printed text and machine-readable zone"
              : "Printed text only"}
          </p>
        </div>
      </div>
      <figcaption>
        U.S. Department of State ·{" "}
        <a href="https://commons.wikimedia.org/wiki/File:United_States_Next_Generation_Passport_signature_and_biodata_page.jpg">
          Public passport specimen ↗
        </a>
      </figcaption>
    </figure>
  );
}
