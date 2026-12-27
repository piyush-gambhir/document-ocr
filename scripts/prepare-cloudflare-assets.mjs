import { cp, glob, mkdir, rm, writeFile } from 'node:fs/promises';
import path from 'node:path';

const basePath = process.argv[2];

if (!basePath || !/^[a-z0-9-]+(\/[a-z0-9-]+)*$/.test(basePath)) {
  throw new Error(
    `Expected a URL-safe base path (e.g. "document-ocr"), got: ${basePath ?? '<none>'}`,
  );
}

const source = path.resolve('out');
const destinationRoot = path.resolve('.cloudflare/assets');
const destination = path.join(destinationRoot, basePath);

await rm(destinationRoot, { recursive: true, force: true });
await mkdir(destination, { recursive: true });
await cp(source, destination, { recursive: true });

// Only match Next's content-hashed filenames. A wildcard header would also
// cache 404s for missing chunks. Cloudflare accepts at most 100 rules.
const hashedAssets = {
  chunks: /^(?:turbopack-)?[0-9][a-z0-9_-]{12}\.(?:css|js)$/,
  media:
    /^[a-zA-Z0-9_.-]+\.[0-9][a-z0-9_-]{12}\.(?:woff2|png|ico|svg|webp|jpg)$/,
};
const rules = [];
for (const [directory, pattern] of Object.entries(hashedAssets)) {
  const prefix = `_next/static/${directory}`;
  for await (const file of glob(`${prefix}/*`, {
    cwd: source,
    withFileTypes: true,
  })) {
    if (!file.isFile() || !pattern.test(file.name)) continue;
    rules.push(
      `/${basePath}/${prefix}/${file.name}\n  ! Cache-Control\n  Cache-Control: public, max-age=31536000, immutable\n`,
    );
  }
}
await writeFile(
  path.join(destinationRoot, '_headers'),
  rules.slice(0, 100).join(''),
);

console.log(`[cloudflare] staged out/ -> .cloudflare/assets/${basePath}/`);
