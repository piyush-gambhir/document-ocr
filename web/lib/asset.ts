/** Next.js adds the base path to links but not to plain URLs, such as image sources. */
export function asset(path: string): string {
  return `${process.env.NEXT_PUBLIC_BASE_PATH ?? ""}${path}`;
}
