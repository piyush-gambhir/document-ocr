import { BrandIcon } from "@/components/brand-icon";
import { site } from "@/lib/site";
import {
  ScanText,
  IdCard,
  ShieldCheck,
  Braces,
  ArrowRight,
  ArrowUpRight,
  Server,
  Plus,
} from "lucide-react";
import { HomeSearch, HomeNav, HomeMotion } from "./home-search";
import styles from "./home.module.css";
import { ServerCodeBlock } from "fumadocs-ui/components/codeblock.rsc";
import Image from "next/image";
import Link from "next/link";

import { CodeTabs } from "@/components/code-tabs";
import { Play } from "@/components/play";
import { PassportDemo } from "@/components/passport-demo";
import { SiteFooter } from "@/components/site-footer";
import { DOCUMENT_GROUPS } from "@/lib/documents";
import { asset } from "@/lib/asset";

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
    <>
      <main className="flex-1">
        <div data-homepage className={styles.landing}>
          <header className={styles.hero} id="home">
            <HomeMotion />
            <HomeNav>
              <Link className={styles.brand} href="#home">
                <ScanText />
                Document OCR
              </Link>
              <Link href="#documents">Documents</Link>
              <Link href="#review">Review</Link>

              <Link href="/docs">Docs</Link>
              <Link href="/docs/deployment">Self-host</Link>
              <HomeSearch
                items={[
                  {
                    title: "Supported documents and passports",
                    keywords: "scan ID Aadhaar PAN identity card OCR",
                    href: "#documents",
                  },
                  { title: "Review extracted fields", href: "/docs/results" },
                  { title: "Privacy", href: "/docs/privacy" },
                  { title: "API reference", href: "/docs/api-reference" },
                  { title: "Quickstart", href: "/docs/quickstart" },
                  { title: "Deployment", href: "/docs/deployment" },
                ]}
              />
              <a href={site.repository} className={styles.demoLink}>
                <BrandIcon name="github" /> GitHub
              </a>
            </HomeNav>
            <div className={styles.mobileLinks}>
              <Link href="/docs/deployment">
                <Server size={17} />
                Self-host
              </Link>
              <a href={site.repository}>
                <BrandIcon name="github" /> GitHub
              </a>
            </div>
            <div className={styles.pitch}>
              <div>
                <h1>Open-source OCR for ID documents</h1>
                <p>
                  Extract names, dates and document numbers from passports and
                  IDs. Check every field against the original scan on your own
                  machine.
                </p>
              </div>
              <Link className={styles.pill} href="/docs/quickstart">
                Get started <ArrowRight />
              </Link>
            </div>
            <div className={styles.art}>
              <a className={styles.pin} href="#demo">
                <strong>Passport scan</strong>Trace each field
              </a>
            </div>
          </header>
          <div className={styles.grid}>
            <section className={styles.shortcuts} aria-label="Shortcuts">
              <span>Explore the reader</span>
              <Link href="#documents">
                <IdCard />
                Documents
              </Link>
              <Link href="/docs/results">
                <ScanText />
                Review
              </Link>
              <Link href="/docs/privacy">
                <ShieldCheck />
                Privacy
              </Link>
              <Link href="/docs/api-reference">
                <Braces />
                API
              </Link>
            </section>
            <section className={styles.intro}>
              <h2>See where each value came from</h2>
              <p>
                Check document support, review the scan and decide what to keep.
              </p>
            </section>
            <div className={styles.cards}>
              <Link data-feature href="#documents">
                <h3>
                  Check document types
                  <ArrowUpRight />
                </h3>
                <p>
                  See which passports and identity cards the pipeline
                  recognizes.
                </p>
              </Link>
              <Link data-feature href="/docs/results">
                <h3>
                  Review results
                  <ArrowUpRight />
                </h3>
                <p>Compare the structured output with the original document.</p>
              </Link>
              <Link data-feature href="/docs/privacy">
                <h3>
                  Manage local data
                  <ArrowUpRight />
                </h3>
                <p>Read how scans and extracted values are handled.</p>
              </Link>
            </div>
          </div>
        </div>

        <section className={styles.showcase} id="demo">
          <div className={styles.caption}>
            <div>
              <small>Interactive demo</small>
              <h2>Every value shows where it came from</h2>
            </div>
            <p>
              Point at a field to see where it appears on the passport. The
              reader checks the numbers in the machine-readable zone.
            </p>
          </div>
          <div className={styles.stage}>
            <PassportDemo />
          </div>
        </section>

        <section id="documents">
          <div className="site-container site-section">
            <div className="max-w-3xl">
              <h2 className="display-2">Sixteen documents, detected for you</h2>
              <p className="lead mt-4">
                You can also pass a country or document type, and the scan fails
                if the page is something else.
              </p>
            </div>
            <div className="mt-12 space-y-3">
              {DOCUMENT_GROUPS.map((group) => (
                <div
                  key={group.title}
                  className="grid gap-x-10 rounded-2xl bg-surface-1 p-5 sm:p-8 lg:grid-cols-[12rem_minmax(0,1fr)]"
                >
                  <h3 className="display-3 pb-3">{group.title}</h3>
                  <ul>
                    {group.documents.map((document) => (
                      <li
                        key={document.name}
                        className="grid gap-x-8 gap-y-1 py-3 text-[0.9375rem] first:pt-0 last:pb-0 md:grid-cols-[13rem_minmax(0,1fr)_10rem]"
                      >
                        <p className="font-medium">
                          {document.name}
                          {document.experimental ? (
                            <span className="block text-sm font-normal text-muted-foreground">
                              Experimental
                            </span>
                          ) : null}
                        </p>
                        <p className="text-muted-foreground">
                          {document.fields}
                        </p>
                        <p className="text-sm text-muted-foreground md:text-right">
                          {document.check === "None"
                            ? "No check"
                            : document.check}
                        </p>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="review">
          <div className="site-container site-section">
            <div className="max-w-3xl">
              <h2 className="display-2">Let a person check the result</h2>
              <p className="lead mt-4">
                The server includes a review page. It shows every value next to
                the part of the image it came from. Correct a value, black out
                what you do not want to share, then export.
              </p>
            </div>
            <Play className="mt-12">
              <div className="frame m-rise">
                <Image
                  src={asset("/review-ui.png")}
                  alt="Review page with the specimen passport on the left and its editable values on the right"
                  width={1400}
                  height={876}
                  className="h-auto w-full"
                />
              </div>
            </Play>
          </div>
        </section>

        <section>
          <div className="site-container site-section grid items-start gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)] lg:gap-20">
            <div>
              <h2 className="display-2">Call it from your code</h2>
              <p className="lead mt-4">
                Use the npm package, the Python function or plain HTTP. All
                three run the same pipeline and return the same result.
              </p>
              <Link
                href="/docs/results"
                className="text-link mt-6 inline-block"
              >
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
          </div>
        </section>

        <section id="deploy">
          <div className="site-container site-section grid gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)] lg:gap-20">
            <div>
              <h2 className="display-2">Run it where your documents are</h2>
              <Link
                href="/docs/deployment"
                className="text-link mt-6 inline-block"
              >
                Deployment guide
              </Link>
            </div>
            <dl>
              {TARGETS.map(([name, detail]) => (
                <div
                  key={name}
                  className="grid gap-x-6 gap-y-1 rounded-xl px-5 py-4 text-[0.9375rem] odd:bg-surface-1 sm:grid-cols-[12rem_1fr]"
                >
                  <dt className="font-medium">{name}</dt>
                  <dd className="text-muted-foreground">{detail}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section>
          <div className="site-container site-section grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)] lg:gap-20">
            <h2 className="display-2">
              It reads documents. It does not verify them.
            </h2>
            <div className="space-y-4 leading-relaxed text-muted-foreground">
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
        <section id="faq" className={styles.faq}>
          <div>
            <small>FAQ</small>
            <h2>Common questions</h2>
          </div>
          <div>
            <details>
              <summary>
                What can I scan?
                <Plus />
              </summary>
              <p>
                Use a photo, a scan or a PDF. Check the document list above for
                supported IDs and experimental formats.
              </p>
            </details>
            <details>
              <summary>
                Can I keep scans on my computer?
                <Plus />
              </summary>
              <p>
                Yes. The npm package starts a local service. You can also run
                the pipeline directly in Python.
              </p>
            </details>
          </div>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
