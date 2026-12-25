# Agent Guidance — `document-ocr`

## Branch, Hosting & Deploy

- Default branch: `main`.
- Hosting: **static Cloudflare Worker only** at `projects.piyushgambhir.com/document-ocr` (no API is hosted).
- Merging to `main` does **NOT** auto-deploy; deploys are manual.
- To deploy, run from `web/`:
  ```bash
  CLOUDFLARE_ACCOUNT_ID=<piyushgambhir-account-id> pnpm run deploy
  ```
  - Always use **`pnpm run deploy`** (NOT `pnpm deploy`, which is pnpm's built-in packaging command).
  - Run `wrangler whoami` and choose the `piyushgambhir` account (the login has multiple accounts for other businesses).
- **Shared hub safety:** Other workers on `projects.piyushgambhir.com` outside `web/wrangler.jsonc` belong to separate projects — **never delete or modify them**.

## Build, Git & Tooling Conventions

- **Next.js static export:** Keep `output: 'export'`, `trailingSlash: true`, `images: { unoptimized: true }`, and `basePath` driven by `NEXT_PUBLIC_BASE_PATH`. Never hardcode root-relative `/asset.png` paths.
- **Git & SSH signing:** Never bypass signing or hooks (`--no-gpg-sign`, `--no-verify`, `commit.gpgsign=false`). If SSH signing fails (`No private key found`), instruct the user to load the key with `SSH_AUTH_SOCK=/run/user/$(id -u)/openssh_agent ssh-add` (do not work around it).
- **Formatting:** Run Prettier matching `.prettierrc` on touched files.
- **Shell cleanup:** Guard variable paths in `rm` (e.g. `rm -f "${D:?}"/N-*.png`) so empty variables never expand to `/`.
- **Python helpers:** Prefer stdlib over optional packages like `PIL`/`Pillow`.
