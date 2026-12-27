import { ScanText } from "lucide-react";

export function Mark({ className }: { className?: string }) {
  return (
    <ScanText className={className} aria-hidden="true" strokeWidth={1.8} />
  );
}

export function Wordmark() {
  return (
    <span className="product-mark">
      <Mark />
      Document OCR
    </span>
  );
}
