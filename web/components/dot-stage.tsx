"use client";

import { type CSSProperties, type ReactNode, useEffect, useRef } from "react";

/** The grid counts from the stage's lower edge. One unit is the gap between two dots. */
const ROWS = 130;
/** Half the columns. Enough for a 3,800 px wide window. */
const REACH = 160;
/** In the lowest rows the colour itself breaks into dots. */
const FADE = 15;
const ENTER_MS = 1100;

/** The colour that dissolves into the page: dots that touch at first and shrink to nothing. */
const coverRadius = (row: number) =>
  row < FADE ? 0.76 * ((row + 1) / FADE) : 0;

/** The second shade, which swells from pinpricks at the top. */
function fieldRadius(row: number) {
  const grown =
    0.05 + 0.3 * Math.max(0, 1 - Math.max(0, row - FADE) / 48) ** 1.3;
  return row < FADE ? Math.min(grown, coverRadius(row) * 0.55) : grown;
}

const layers = [
  { name: "cover", radius: coverRadius, rows: FADE },
  { name: "field", radius: fieldRadius, rows: ROWS },
] as const;

/**
 * A field of dots around whatever stands on it, breaking up into the page below.
 * The SVG is the finished picture and all that shows without scripts or with reduced motion.
 * Otherwise a canvas takes over: the dots swell in, then part around the pointer.
 */
export function DotStage({ children }: { children: ReactNode }) {
  const root = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    if (!root.current || !canvas.current) return;
    return animate(root.current, canvas.current);
  }, []);

  return (
    <div
      ref={root}
      className="stage"
      style={{ "--rows": ROWS, "--columns": REACH * 2 } as CSSProperties}
    >
      <svg
        aria-hidden="true"
        viewBox={`${-REACH} 0 ${REACH * 2} ${ROWS}`}
        fill="none"
        strokeLinecap="round"
      >
        {/* Dashes of no length with round ends: one line draws a whole row of dots. */}
        {layers.map(({ name, radius, rows }) => (
          <g key={name} data-layer={name} strokeDasharray="0 1">
            {Array.from({ length: rows }, (_, row) => (
              <path
                key={row}
                d={`M${-REACH} ${ROWS - row - 0.5}H${REACH}`}
                strokeWidth={(radius(row) * 2).toFixed(2)}
              />
            ))}
          </g>
        ))}
        <g data-layer="pop" />
      </svg>
      <canvas ref={canvas} aria-hidden="true" />
      <div>{children}</div>
      {/* Where the solid colour ends. The header watches it. */}
      <span data-field-end />
    </div>
  );
}

function animate(root: HTMLDivElement, canvas: HTMLCanvasElement) {
  const context = canvas.getContext("2d");
  const hero = root.closest("section");
  if (!context || !hero) return;

  const still = window.matchMedia("(prefers-reduced-motion: reduce)");
  const pointer = { x: 0, y: 0, toX: 0, toY: 0, force: 0, toForce: 0 };
  const color = (layer: string) =>
    getComputedStyle(root.querySelector(`[data-layer=${layer}]`)!).stroke;
  const colors = {
    cover: color("cover"),
    field: color("field"),
    pop: color("pop"),
  };
  const started = performance.now();
  let ripples: { x: number; y: number; at: number }[] = [];
  let size = { width: 0, height: 0, gap: 1 };
  let last = 0;
  let frame = 0;
  let visible = false;

  const measure = () => {
    const gap =
      Number.parseFloat(getComputedStyle(root.querySelector("svg")!).height) /
      ROWS;
    const ratio = Math.min(2, window.devicePixelRatio);
    size = { width: root.offsetWidth, height: root.offsetHeight, gap };
    canvas.width = Math.round(size.width * ratio);
    canvas.height = Math.round(size.height * ratio);
    // x is 0 mid-page, y is 0 at the lower edge and grows upwards.
    context.setTransform(
      gap * ratio,
      0,
      0,
      -gap * ratio,
      canvas.width / 2,
      canvas.height,
    );
  };

  const draw = (now: number) => {
    root.dataset.live = "";
    const step = Math.min(3, (now - last) / 16.67);
    last = now;
    const ease = 1 - 0.82 ** step;
    pointer.x += (pointer.toX - pointer.x) * ease;
    pointer.y += (pointer.toY - pointer.y) * ease;
    pointer.force += (pointer.toForce - pointer.force) * ease * 0.6;
    ripples = ripples.filter(({ at }) => now - at < 1300);
    const age = (now - started) / ENTER_MS;
    const reach = Math.ceil(size.width / size.gap / 2) + 1;
    const top = Math.ceil(size.height / size.gap);

    context.clearRect(-reach, 0, reach * 2, top + 1);
    const cover = new Path2D();
    for (let row = 0; row < FADE; row++) {
      const radius = coverRadius(row);
      for (let x = -reach; x <= reach; x++) {
        cover.moveTo(x + radius, row + 0.5);
        cover.arc(x, row + 0.5, radius, 0, 6.2832);
      }
    }
    context.fillStyle = colors.cover;
    context.fill(cover);

    const field = new Path2D();
    const lit = new Path2D();
    for (let row = 0; row < top; row++) {
      const full = fieldRadius(row);
      for (let x = -reach; x <= reach; x++) {
        let px = x;
        let py = row + 0.5;
        let radius = full;
        let glow = 0;
        if (age < 1.7) {
          const wait = Math.min(
            1,
            Math.hypot(x, row - 30) / Math.min(reach * 1.1, 70),
          );
          radius *= Math.max(0, Math.min(1, (age - wait) / 0.7));
          if (radius === 0) continue;
        }
        if (pointer.force > 0.01) {
          const dx = px - pointer.x;
          const dy = py - pointer.y;
          const near = dx * dx + dy * dy;
          if (near < 169) {
            const distance = Math.sqrt(near) || 1;
            const pull = (1 - distance / 13) ** 2 * pointer.force;
            px += (dx / distance) * pull * 4.2;
            py += (dy / distance) * pull * 4.2;
            glow = pull * 1.7;
          }
        }
        for (const ripple of ripples) {
          const t = (now - ripple.at) / 1300;
          const dx = px - ripple.x;
          const dy = py - ripple.y;
          const distance = Math.hypot(dx, dy) || 1;
          const edge = 1 - Math.abs(distance - t * 90) / 7;
          if (edge > 0) {
            const push = edge * edge * (1 - t) * 1.8;
            px += (dx / distance) * push;
            py += (dy / distance) * push;
            glow = Math.max(glow, push * 0.7);
          }
        }
        if (glow > 0) radius = Math.min(0.5, radius * (1 + glow * 1.6));
        const into = glow > 0.32 && row > FADE ? lit : field;
        into.moveTo(px + radius, py);
        into.arc(px, py, radius, 0, 6.2832);
      }
    }
    context.fillStyle = colors.field;
    context.fill(field);
    context.fillStyle = colors.pop;
    context.fill(lit);

    const moving =
      age < 1.7 ||
      ripples.length > 0 ||
      Math.abs(pointer.toForce - pointer.force) > 0.01 ||
      Math.hypot(pointer.toX - pointer.x, pointer.toY - pointer.y) > 0.02;
    frame = moving ? requestAnimationFrame(draw) : 0;
  };

  /** Draws until everything has settled, then costs nothing. */
  const wake = () => {
    if (frame || !visible || still.matches) return;
    last = performance.now();
    frame = requestAnimationFrame(draw);
  };
  const sleep = () => {
    cancelAnimationFrame(frame);
    frame = 0;
  };
  const place = (event: PointerEvent) => {
    const box = root.getBoundingClientRect();
    return {
      x: (event.clientX - box.left - size.width / 2) / size.gap,
      y: (box.bottom - event.clientY) / size.gap,
    };
  };
  const move = (event: PointerEvent) => {
    if (event.pointerType !== "mouse") return;
    const { x, y } = place(event);
    if (pointer.force < 0.02) Object.assign(pointer, { x, y });
    Object.assign(pointer, { toX: x, toY: y, toForce: 1 });
    wake();
  };
  const leave = () => {
    pointer.toForce = 0;
    wake();
  };
  const tap = (event: PointerEvent) => {
    ripples.push({ ...place(event), at: performance.now() });
    wake();
  };
  const settle = () => {
    sleep();
    if (still.matches) root.removeAttribute("data-live");
    wake();
  };

  const repaint = () => {
    measure();
    if (still.matches) return;
    sleep();
    draw(performance.now());
  };
  const resize = new ResizeObserver(repaint);
  const seen = new IntersectionObserver(([entry]) => {
    visible = entry!.isIntersecting;
    if (visible) wake();
    else sleep();
  });

  resize.observe(root);
  seen.observe(root);
  still.addEventListener("change", settle);
  hero.addEventListener("pointermove", move, { passive: true });
  hero.addEventListener("pointerleave", leave);
  root.addEventListener("pointerdown", tap, { passive: true });
  return () => {
    sleep();
    resize.disconnect();
    seen.disconnect();
    still.removeEventListener("change", settle);
    hero.removeEventListener("pointermove", move);
    hero.removeEventListener("pointerleave", leave);
    root.removeEventListener("pointerdown", tap);
  };
}
