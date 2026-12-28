import { ServerCodeBlock } from "fumadocs-ui/components/codeblock.rsc";
import type { Viewport } from "next";
import Link from "next/link";

import { CodeTabs } from "@/components/code-tabs";
import { DocumentPicker } from "@/components/document-picker";
import { DotStage } from "@/components/dot-stage";
import { PassportDemo } from "@/components/passport-demo";
import { SiteProvider } from "@/components/provider";
import { RedactDemo } from "@/components/redact-demo";
import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";
import { StartBar } from "@/components/start-bar";
import { fieldColor } from "@/lib/theme-color";

/** The page opens on the hero, so the browser's bar starts in its colour. */
export const viewport: Viewport = {
  colorScheme: "dark",
  themeColor: fieldColor,
};

const moreLink = "text-link inline-flex min-h-11 items-center";

const NODE = `import { DocumentOCR } from "document-ocr"

const ocr = new DocumentOCR()
const result = await ocr.scan(imageBuffer)

if (result.status === "success" && result.documentType === "passport" && result.fields) {
  console.log(result.fields.passportNumber, result.mrzValid)
}

await ocr.stop()`;

const PYTHON = `from core.pipeline import scan

result = scan("passport.png", include_evidence=True).to_dict()

print(result["documentType"])     # "passport"
print(result["fields"]["surname"])
print(result["fieldEvidence"])    # where each value was read`;

const HTTP = `curl http://localhost:8000/scan \\
  -F image=@passport.png \\
  -F include_evidence=true`;

const TARGETS = [
  [
    "Your computer",
    "The npm package starts a local server for you. Documents stay on the machine.",
  ],
  [
    "Your server",
    "Docker Compose with HTTPS from Caddy, and optional queued jobs.",
  ],
  ["Google Cloud Run", "Private by default. Scales to zero when idle."],
  [
    "AWS Lambda",
    "Called with IAM. Can read documents from a private S3 bucket.",
  ],
  [
    "Cloudflare Containers",
    "A Worker checks the token before a container starts.",
  ],
];

export default function HomePage() {
  return (
    <SiteProvider>
      <SiteHeader overField />
      <main className="grid flex-1 gap-20 pb-20 sm:gap-28 sm:pb-28">
        <section className="hero">
          <div className="wrap flex flex-col items-center pt-5 pb-7 text-center sm:pt-8 sm:pb-9">
            <h1 className="display">Turn ID documents into data</h1>
            <p className="mt-4 mb-5 max-w-[46rem] text-[1.0625rem] leading-normal text-balance sm:mt-5 sm:mb-6 sm:text-xl">
              Open-source OCR for passports and IDs, on your own machine. Check
              every field against the original scan.
            </p>
            <StartBar />
          </div>
          <DotStage>
            <div className="wrap">
              <PassportDemo />
            </div>
          </DotStage>
        </section>

        <section id="documents" className="wrap">
          <h2 className="title">Sixteen documents, detected for you</h2>
          <p className="mt-3 mb-8 max-w-[46rem] text-lg text-soft">
            Send a photo, a scan or a PDF. You can also name the country or
            document type, and the scan fails if the page is something else.
          </p>
          <DocumentPicker />
        </section>

        <section id="review" className="wrap">
          <h2 className="title">Check it, then cover what’s private</h2>
          <p className="mt-3 mb-8 max-w-[46rem] text-lg text-soft">
            Your server has a review page. See each value next to the part of
            the image it came from, correct it, black out what you don’t want to
            share, then export.
          </p>
          <RedactDemo />
          <p className="mt-5">
            <Link href="/docs/review-and-redact" className={moreLink}>
              Review and redact
            </Link>
          </p>
        </section>

        <section className="wrap">
          <div className="grid gap-x-16 gap-y-8 rounded-3xl bg-field px-6 py-10 text-field-ink sm:p-14 lg:grid-cols-[1.25fr_1fr] lg:items-end">
            <h2 className="text-[clamp(2.375rem,5.4vw,4.75rem)] leading-[0.96] font-semibold tracking-[-0.048em] text-balance">
              It reads documents. It does not verify them.
            </h2>
            <div className="grid gap-4 leading-relaxed sm:text-lg sm:leading-relaxed">
              <p>
                A passed check digit means a number was read correctly. It does
                not mean the document is real or belongs to the person who sent
                it. This tool does not detect fraud, and does not meet KYC rules
                on its own.
              </p>
              <p>
                It is beta software. Accuracy on real Indian documents has not
                been measured yet, so test it with your own documents first.
              </p>
            </div>
          </div>
        </section>

        <section className="wrap grid gap-x-16 gap-y-7 lg:grid-cols-[22rem_minmax(0,1fr)]">
          <div>
            <h2 className="title">Call it from your code</h2>
            <p className="mt-3 leading-relaxed text-soft">
              Use the npm package, the Python function or plain HTTP. All three
              run the same pipeline and return the same result.
            </p>
            <Link href="/docs/results" className={`${moreLink} mt-2`}>
              Understand the result
            </Link>
          </div>
          <CodeTabs
            tabs={[
              {
                label: "Node.js",
                content: <ServerCodeBlock lang="ts" code={NODE} />,
              },
              {
                label: "Python",
                content: <ServerCodeBlock lang="python" code={PYTHON} />,
              },
              {
                label: "HTTP",
                content: <ServerCodeBlock lang="bash" code={HTTP} />,
              },
            ]}
          />
        </section>

        <section
          id="deploy"
          className="wrap grid gap-x-16 gap-y-7 lg:grid-cols-[22rem_minmax(0,1fr)]"
        >
          <div>
            <h2 className="title">Run it where your documents are</h2>
            <Link href="/docs/deployment" className={`${moreLink} mt-3`}>
              Deployment guide
            </Link>
          </div>
          <dl className="grid gap-2">
            {TARGETS.map(([name, detail]) => (
              <div
                key={name}
                className="grid gap-x-6 gap-y-1 rounded-xl bg-raised px-5 py-4 sm:grid-cols-[12rem_1fr]"
              >
                <dt className="font-semibold">{name}</dt>
                <dd className="leading-relaxed text-soft">{detail}</dd>
              </div>
            ))}
          </dl>
        </section>
      </main>
      <SiteFooter />
    </SiteProvider>
  );
}
