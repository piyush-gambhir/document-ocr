/** The favicon's ID card. Inside out, it also reads on the site's own colour. */
export function SiteMark({ insideOut = false }: { insideOut?: boolean }) {
  const [card, print] = insideOut ? ["#fff", "#7a1f74"] : ["#7a1f74", "#fff"];
  return (
    <svg viewBox="2 2 20 20" aria-hidden="true" className="size-6 shrink-0">
      <rect x="2" y="3" width="20" height="18" rx="4" fill={card} />
      <rect x="5" y="6.5" width="5" height="6" rx="1" fill={print} />
      <path
        d="M12.5 8H19M12.5 11.5H17M5 17h14"
        stroke={print}
        strokeWidth="1.8"
      />
    </svg>
  );
}
