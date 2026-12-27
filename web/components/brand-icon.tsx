import Image from "next/image";
import { asset } from "@/lib/asset";
export function BrandIcon({
  name,
  size = 18,
}: {
  name: string;
  size?: number;
}) {
  return (
    <Image
      unoptimized
      alt=""
      aria-hidden="true"
      width={size}
      height={size}
      style={{
        width: size,
        height: size,
        objectFit: "contain",
        display: "inline-block",
        verticalAlign: "middle",
        flexShrink: 0,
      }}
      src={asset(`/brands/${name}.png`)}
    />
  );
}
