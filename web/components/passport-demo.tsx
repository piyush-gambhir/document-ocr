"use client";

import { useEffect, useRef, useState } from "react";
import { asset } from "@/lib/asset";

type Box = [x: number, y: number, width: number, height: number];

type Field = {
  name: string;
  value: string;
  source: string;
  boxes: Box[];
};

// Pixel positions in specimen-passport.png, which is 1640 × 1196.
const MRZ_START = 135;
const MRZ_STEP = 31.35;
const mrz = (row: 0 | 1, from: number, length: number): Box => [
  MRZ_START + from * MRZ_STEP - 5,
  row === 0 ? 972 : 1038,
  length * MRZ_STEP,
  56,
];

const CHECKED = "Machine-readable zone, check digit passed";
const ZONE = "Machine-readable zone";
const PRINTED = "Printed text";

const FIELDS: Field[] = [
  {
    name: "surname",
    value: "ERIKSSON",
    source: ZONE,
    boxes: [[490, 349, 180, 46], mrz(0, 5, 8)],
  },
  {
    name: "givenNames",
    value: "ANNA MARIA",
    source: ZONE,
    boxes: [[490, 449, 224, 46], mrz(0, 15, 10)],
  },
  {
    name: "passportNumber",
    value: "L898902C3",
    source: CHECKED,
    boxes: [[820, 249, 204, 46], mrz(1, 0, 9)],
  },
  {
    name: "nationality",
    value: "UTO",
    source: ZONE,
    boxes: [[490, 549, 166, 46], mrz(1, 10, 3)],
  },
  {
    name: "dateOfBirth",
    value: "1974-08-12",
    source: CHECKED,
    boxes: [[490, 649, 226, 46], mrz(1, 13, 6)],
  },
  {
    name: "sex",
    value: "F",
    source: ZONE,
    boxes: [[960, 649, 40, 46], mrz(1, 20, 1)],
  },
  {
    name: "expiryDate",
    value: "2012-04-15",
    source: CHECKED,
    boxes: [[960, 849, 218, 46], mrz(1, 21, 6)],
  },
  {
    name: "issueDate",
    value: "16 APR 2007",
    source: PRINTED,
    boxes: [[490, 849, 218, 46]],
  },
  {
    name: "placeOfBirth",
    value: "ZENITH",
    source: PRINTED,
    boxes: [[490, 749, 140, 46]],
  },
];

export function PassportDemo() {
  const [active, setActive] = useState(0);
  const [pass, setPass] = useState(0);
  const [touched, setTouched] = useState(false);
  const [visible, setVisible] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const field = FIELDS[active];

  useEffect(() => {
    const observer = new IntersectionObserver(
      ([entry]) => setVisible(entry.isIntersecting),
      { threshold: 0.35 },
    );
    if (root.current) observer.observe(root.current);
    return () => observer.disconnect();
  }, []);

  // Reads one value after another until someone takes over.
  useEffect(() => {
    if (touched || !visible) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const timer = setTimeout(() => {
      const next = (active + 1) % FIELDS.length;
      if (next === 0) setPass((count) => count + 1);
      setActive(next);
    }, 1400);
    return () => clearTimeout(timer);
  }, [active, touched, visible]);

  const choose = (index: number) => {
    setTouched(true);
    setActive(index);
  };

  return (
    <figure ref={root}>
      <div className="frame grid lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
        <svg
          viewBox="86 78 1468 1030"
          role="img"
          aria-label={`Fictional passport from Utopia, marked as a specimen. Highlighted: ${field.name}`}
          className="block w-full"
        >
          <image
            href={asset("/specimen-passport.png")}
            width="1640"
            height="1196"
            preserveAspectRatio="none"
          />
          {/* One highlight per place, which glides between values. */}
          {[0, 1].map((slot) => {
            const box = field.boxes[slot] ?? field.boxes[0];
            return (
              <rect
                key={slot}
                rx="5"
                fill="oklch(0.6 0.2 330)"
                fillOpacity="0.16"
                stroke="oklch(0.5 0.19 330)"
                strokeWidth="4"
                style={{
                  x: box[0] - 6,
                  y: box[1] - 4,
                  width: box[2] + 12,
                  height: box[3] + 8,
                  transition: "all 420ms cubic-bezier(0.3, 0.9, 0.2, 1)",
                }}
              />
            );
          })}
          <defs>
            <linearGradient id="beam" x1="0" x2="0" y1="0" y2="1">
              <stop
                offset="0"
                stopColor="oklch(0.65 0.22 330)"
                stopOpacity="0"
              />
              <stop
                offset="1"
                stopColor="oklch(0.65 0.22 330)"
                stopOpacity="0.45"
              />
            </linearGradient>
          </defs>
          <g key={pass} className="scan-beam">
            <rect x="86" y="78" width="1468" height="250" fill="url(#beam)" />
            <rect
              x="86"
              y="324"
              width="1468"
              height="6"
              fill="oklch(0.6 0.24 330)"
            />
          </g>
          {FIELDS.map((item, index) =>
            item.boxes.map(([x, y, width, height]) => (
              <rect
                key={`${item.name}-${y}`}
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

        <div className="flex flex-col justify-between gap-2 p-2 sm:p-3">
          <ul className="grid grid-cols-2 gap-1 sm:grid-cols-3 lg:flex-1 lg:auto-rows-fr lg:grid-cols-2">
            {FIELDS.map((item, index) => (
              <li key={item.name}>
                <button
                  type="button"
                  aria-pressed={index === active}
                  onMouseEnter={() => choose(index)}
                  onFocus={() => choose(index)}
                  onClick={() => choose(index)}
                  className="size-full cursor-pointer rounded-lg px-3 py-2 text-left transition-colors duration-200 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring aria-pressed:bg-brand-soft"
                >
                  <span className="block font-mono text-[0.6875rem] text-muted-foreground">
                    {item.name}
                  </span>
                  <span className="mt-0.5 block text-sm font-medium tabular-nums">
                    {item.value}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <p className="flex flex-wrap justify-between gap-x-4 gap-y-1 rounded-lg bg-surface-3 px-3 py-3 text-sm">
            <span className="text-muted-foreground">Read from</span>
            <span>{field.source}</span>
          </p>
        </div>
      </div>
      <figcaption className="mt-3 text-sm text-muted-foreground">
        Fictional specimen from the ICAO passport standard.
      </figcaption>
    </figure>
  );
}
