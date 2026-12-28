import { ScanText } from "lucide-react";

export function Wordmark() {
  return (
    <span className="product-mark">
      <ScanText aria-hidden="true" strokeWidth={1.8} />
      Document OCR
    </span>
  );
}
