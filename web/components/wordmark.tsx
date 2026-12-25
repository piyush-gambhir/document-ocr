import { site } from "@/lib/site";

export function Mark({ className }: { className?: string }) {
  const paper = 'var(--brand)';
  const ink = 'var(--brand-foreground)';

  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden className={className}>
      <rect x="2" y="3" width="20" height="18" rx="2" fill={paper} />
      <rect
        x="5"
        y="6.5"
        width="5"
        height="6"
        rx="1"
        fill={ink}
      />
      <path
        d="M12.5 8H19M12.5 11.5H17M5 17h14"
        stroke={ink}
        strokeOpacity=".65"
        strokeWidth="1.8"
      />
    </svg>
  );
}

export function Wordmark() {
  return (
    <span className="inline-flex items-center gap-2 text-[0.9375rem] leading-none font-semibold tracking-[-0.02em]">
      <Mark className="size-5 shrink-0" />
      {site.name}
    </span>
  );
}
