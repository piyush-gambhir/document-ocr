# document-ocr

Local-first OCR pipeline for passports, Indian KYC documents, and experimental US identity/immigration/tax documents. It
preprocesses scans, classifies the document, runs targeted OCR with RapidOCR
(PP-OCRv5), and extracts structured fields—including passport MRZ data, Indian
passport back-page fields, and identifier/holder fields for PAN, Aadhaar,
driving licences, voter IDs, MGNREGA/NREGA job cards, and National Population
Register (NPR) name-and-address letters.

Ships as a Python package with a FastAPI server, plus an npm wrapper at [`packages/passport-ocr`](packages/passport-ocr) that auto-spawns the Python server for Node.js consumers.

> [!IMPORTANT]
> This project is beta software for data extraction. It does not establish
> document authenticity, verify identity against an issuing authority, detect
> fraud, or by itself satisfy KYC obligations. Evaluate it on your own legally
> obtained dataset before production use.

Version 3.1 adds US document profiles, PDF417/TD1/visa parsing, country hints,
field evidence, native PDF text, grouped pages, batch scans, a browser review UI,
redaction, and optional encrypted jobs. See [FEATURES.md](FEATURES.md) for the
contracts and coverage limits and [HOSTING.md](HOSTING.md) for Cloud Run, Lambda,
Cloudflare Containers, servers, Terraform, and the deployment CLI.

## Example

A fictional passport data page using the ICAO Doc 9303 "Utopia" specimen data,
rendered by [`scripts/render_readme_specimen.py`](scripts/render_readme_specimen.py):

<img src="docs/images/specimen-passport.png" alt="Fictional Utopia passport data page marked SPECIMEN, NOT A REAL ID" width="420">

```bash
curl -s -F image=@docs/images/specimen-passport.png http://localhost:8000/scan \
  | jq '{status, documentType, confidence, mrzValid, fields}'
```

```json
{
  "status": "success",
  "documentType": "passport",
  "confidence": 0.995,
  "mrzValid": true,
  "fields": {
    "surname": "ERIKSSON",
    "givenNames": "ANNA MARIA",
    "fullName": "ANNA MARIA ERIKSSON",
    "passportNumber": "L898902C3",
    "nationality": "UTO",
    "dateOfBirth": "1974-08-12",
    "sex": "F",
    "expiryDate": "2012-04-15",
    "issueDate": "16 APR 2007",
    "placeOfBirth": "ZENITH",
    "countryCode": "UTO"
  }
}
```

Identity fields come from the MRZ, whose check digits passed. `issueDate` and
`placeOfBirth` are read from the printed labels and returned as printed.
`issueDate` stays empty unless it is a complete date after the birth date, before the
expiry date and not in the future; a two-digit year counts when the month is in letters
(`13 APR /AVR 20`). The `/review` page shows each value next to the
OCR or MRZ region it came from:

<img src="docs/images/review-ui.png" alt="Review page with the specimen loaded and the surname field highlighted on the image and in the MRZ" width="720">

## Supported documents

| Document | Key fields extracted | Identifier validation |
|---|---|---|
| Passport (biodata) | name, passport no., nationality, DOB, sex, expiry/issue dates, place of birth | TD3 MRZ ICAO check digits |
| Passport (back page) | father/mother/spouse, address, file no., old passport details | — |
| PAN card | PAN, name, father's name, DOB | PAN format + holder-type char |
| Aadhaar (front/back) | Aadhaar no. (+ VID, masked-card support), name, DOB/YOB, gender, address, pincode | Verhoeff checksum |
| Driving licence | DL no., name, DOB, issue/validity dates (NT + TR), address, blood group, vehicle class | DL format |
| Voter ID (EPIC) | EPIC no., name, relation name + type, gender, DOB/age | EPIC format |
| MGNREGA/NREGA job card | job-card no., household head, registration/validity, location, category/BPL, adult members | Conservative hierarchical format |
| NPR name/address letter | reference no., resident name, address, pincode, issue date | Not offline-verifiable |

Together with the existing passport path, this covers the officially valid
document categories listed in the
[RBI KYC Master Direction](https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=11566);
PAN is supported as a separate tax identifier.

The document type is detected automatically; `/scan` returns the matching
field block (`fields`/`backPageFields` for passports, or `panFields`,
`aadhaarFields`, `drivingLicenceFields`, `voterIdFields`,
`nregaJobCardFields`, or `nprLetterFields`) keyed by `documentType`.

NREGA and NPR support is experimental until measured against a representative
private image dataset. The extraction layer handles multiple label/layout
variants, but deterministic text-region tests are not evidence of real-image
accuracy.

Country/document hints route through full-page classification rather than relying
on an ambiguous passport crop. New structured-document evidence can also override
generic passport-like labels. Unknown or conflicting document hints fail explicitly.

## Quickstart

### Python

Requires Python 3.14 and [`uv`](https://github.com/astral-sh/uv).

```bash
make install
make dev          # uvicorn on :8000 with reload
```

Scan a document:

```bash
curl -F image=@/path/to/document.jpg \
  http://localhost:8000/scan
```

### Docker

```bash
make docker-build
docker run --rm -p 8000:8000 passport-ocr
```

The image pre-downloads PP-OCRv5 models at build time so the first request is fast.

### Node.js (npm package)

Development and publishing use Node.js 26.15.1. The SDK retains its Node.js 18
or later runtime requirement.

```bash
npm install document-ocr
```

When npm blocks dependency install scripts, approve this package and finish its
local Python setup:

```bash
npm install-scripts approve document-ocr
npm rebuild document-ocr
```

```ts
import { DocumentOCR } from 'document-ocr';

const ocr = new DocumentOCR();
const result = await ocr.scan(imageBuffer);

if (result.status === 'success' && result.documentType === 'passport') {
  console.log(result.fields.passportNumber, result.mrzValid);
}
await ocr.stop();
```

The package auto-creates a `.venv`, installs the Python deps, and manages the local server lifecycle. See [`packages/passport-ocr/README.md`](packages/passport-ocr/README.md) for full options including HTTP mode.

## HTTP API

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/ready` | `503` until OCR models finish loading |
| GET | `/documents` | Document profiles and runtime capabilities |
| POST | `/scan` | Single scan with country/document hints and optional evidence |
| POST | `/scan/batch` | Independent inputs, preserving order |
| POST | `/scan/document` | Grouped front/back images or all PDF pages, with conflict detection |
| GET | `/review` | Browser review, corrections and export |
| POST | `/preview`, `/redact` | Normalized preview or selected raster redactions |
| POST | `/jobs` | Optional persistent-server queue |
| GET / DELETE | `/jobs/{id}` | Poll or delete a retained job |

`/scan` accepts images and PDFs up to 10 MB. Concurrency is serialized
internally. Set `API_TOKEN` to require
`Authorization: Bearer <token>` on document and job endpoints. For internet-facing deployments,
use platform IAM or an API gateway in addition to application-level controls.
Incomplete or semantically invalid non-passport extractions return HTTP `422`
with the full structured failure result.

## Output

```jsonc
{
  "status": "success",                  // success | failure | unsupported_page
  "documentType": "passport",           // passport | pan | aadhaar | driving_licence | voter_id | nrega_job_card | npr_letter | unknown
  "pageType": "passport_biodata",       // same document values, plus passport_biodata | passport_non_biodata | unknown
  "confidence": 0.91,
  "fields": {
    "surname": "...", "givenNames": "...", "fullName": "...",
    "passportNumber": "...", "nationality": "IND",
    "dateOfBirth": "1990-05-21", "sex": "M",
    "expiryDate": "2030-04-12", "issueDate": "2020-04-13",
    "placeOfBirth": "...", "countryCode": "IND"
  },
  "backPageFields": {
    "fatherName": "...", "motherName": "...", "spouseName": "...",
    "address": "...", "pincode": "...", "city": "...", "state": "...",
    "fileNumber": "...", "oldPassportNumber": "...",
    "oldPassportDateOfIssue": "...", "oldPassportPlaceOfIssue": "..."
  },
  // Exactly one document block is populated, keyed by documentType; the rest
  // are null. (passport uses fields/backPageFields above.)
  "panFields":            { "panNumber": "...", "name": "...", "fatherName": "...", "dateOfBirth": "..." },
  "aadhaarFields":        { "aadhaarNumber": "...", "name": "...", "dateOfBirth": "...", "yearOfBirth": null,
                            "gender": "...", "address": "...", "pincode": "...", "checksumValid": true,
                            "aadhaarMasked": false, "aadhaarLast4": "...", "vid": null },
  "drivingLicenceFields": { "dlNumber": "...", "name": "...", "dateOfBirth": "...", "issueDate": "...",
                            "validityDate": "...", "address": "...", "relationName": "...", "bloodGroup": "...",
                            "classOfVehicle": "...", "validityDateTransport": null },
  "voterIdFields":        { "epicNumber": "...", "name": "...", "relationName": "...", "relationType": "father",
                            "gender": "...", "dateOfBirth": "...", "age": null },
  "nregaJobCardFields":   { "jobCardNumber": "...", "headOfHousehold": "...", "category": "SC",
                            "registrationDate": "...", "validityFrom": "...", "validityTo": "...",
                            "address": "...", "village": "...", "gramPanchayat": "...", "block": "...",
                            "district": "...", "state": "...", "bplStatus": true, "familyId": "...",
                            "members": [{ "serialNumber": "1", "name": "...",
                                          "fatherOrHusbandName": "...", "gender": "FEMALE", "age": 39 }] },
  "nprLetterFields":      { "referenceNumber": "...", "name": "...", "address": "...",
                            "pincode": "...", "issueDate": "..." },
  "mrzRaw": ["P<IND...", "..."], "mrzValid": true,
  "lowConfidence": false,
  "identifierValid": null,              // format/checksum only; never an authenticity verdict
  "missingRequiredFields": [],
  "errors": [], "warnings": [],
  "processingMs": 412
}
```

## Pipeline

1. `preprocess` — orientation, document boundary detection, perspective correction, quality checks
2. `classify_passport_page` — biodata vs non-biodata vs not-a-passport (cheap bottom-crop probe)
3. passport path: `run_ocr` (RapidOCR PP-OCRv5, full-page enrichment and visual cross-checks even when the cropped MRZ is valid) → `parse_mrz` (TD3 MRZ with per-field + overall checksum validation) → `extract_back_page` (bilingual label-aware extraction) → `validate` (cross-checks MRZ vs visual fields, computes confidence)
4. non-passport path: `classify_document` routes full-page OCR to the matching
   extractor (`pan` / `aadhaar` / `driving_licence` / `voter_id` /
   `nrega_job_card` / `npr_letter`), checks minimum required fields, validates
   identifiers where possible, and fails closed on partial or semantically
   implausible records

For non-passport documents, `status: "success"` means the extractor returned
the document-specific minimum field set and passed a conservative OCR-region
confidence gate. Alternate model readings for the same detected geometry count
once. `identifierValid` means only an offline format/checksum check passed. NPR
references have no universal public checksum, so this value is `null`; it is
never evidence of authenticity.

### Non-passport OCR languages

The default recognition behavior is unchanged (`en`, with the existing
automatic fallback). If the expected KYC population uses a known script, run
up to four recognition passes only on the non-passport path:

```bash
DOCUMENT_OCR_KYC_LANGS=en,devanagari make dev
```

Available values are `en`, `latin`, `devanagari`, `ka` (Kannada), `ta`
(Tamil), and `te` (Telugu). Extra models increase latency and memory. The
bundled RapidOCR version has no Bengali recognition model: Bengali-labelled
extractor fixtures prove parsing behavior only, not Bengali image OCR. Select
languages and release thresholds from measured benchmark slices. Server
readiness initializes every configured model so model-download or startup
failures are reported before the first scan. Unsupported names or more than
four configured models fail readiness instead of silently falling back.

Single entry point: `core.pipeline.scan(image_input)`.

### Verification

Run `make test` for Python and SDK regressions. Use `make benchmark-public` and
`make benchmark-http` with the downloaded samples below for actual OCR accuracy
and API verification. Locally generated smoke fixtures are not used for the
active evaluation.

Use `make benchmark` with a private passport manifest following
[`benchmarks/PASSPORT_DATASET.md`](benchmarks/PASSPORT_DATASET.md), or
`make benchmark-kyc KYC_MANIFEST=/secure/path/manifest.json` following
[`benchmarks/KYC_DATASET.md`](benchmarks/KYC_DATASET.md), to measure actual image
accuracy. Missing required coverage fails the release gates.

See [`AUDIT.md`](AUDIT.md) for historical implementation review. Current accuracy
claims use the [dataset-only evaluation](benchmarks/ALL_DOCUMENTS_EVALUATION.md).

## Deployment

The same pipeline runs as a container, on Cloud Run, or on AWS Lambda. Copy
`.env.deploy.example` to `.env.deploy.<env>` and fill in the relevant values
first (Docker Hub and/or GCP).

Cloud Run and Lambda deployments are authenticated by default. Do not expose
an identity-document endpoint publicly without authentication, authorization,
rate limiting, encrypted transport, and an explicit data-retention policy.

### Cloud Run (recommended)

```bash
# Build deploy/docker/Dockerfile, push to Artifact Registry, deploy the service.
bash deploy/cloudrun/deploy.sh production
# or via Cloud Build:
gcloud builds submit --config deploy/cloudrun/cloudbuild.yaml \
  --substitutions=_REGION=asia-south1,_SERVICE=document-ocr
```

Service config is generated by [`deploy/cloudrun/render_service.py`](deploy/cloudrun/render_service.py)
(2 GiB / 2 vCPU, `containerConcurrency: 1` since OCR is serialized). The `economy`
profile scales to zero; `DOCUMENT_OCR_PROFILE=warm` keeps one instance ready to
reduce cold starts. See [hosting profiles](HOSTING.md) for deployment settings.

### AWS Lambda (container image)

The SDK's `mode: 'lambda'` invokes a function that takes `{ "image_base64": "..." }`.

```bash
cd deploy/lambda
DOCKER_BUILDKIT=1 sam build --use-buildkit && sam deploy --guided   # uses Dockerfile.lambda + template.yaml
```

The handler ([`deploy/lambda/handler.py`](deploy/lambda/handler.py)) returns the
raw scan result on success and an `{statusCode, body}` envelope for errors.
The included SAM template supports IAM-authenticated direct invocation and does
not create a public API Gateway endpoint.

## Tests & benchmarks

```bash
make test
make build
```

The per-document extractors are covered by deterministic `TextRegion` fixtures
under `tests/python/test_*_extractor.py`. These tests verify parsing and
validation behavior; they are not a claim of real-world OCR accuracy.

For the legacy passport image benchmark, place its private dataset and
`manifest.json` under `benchmark-data/` and run:

```bash
make benchmark
```

For a non-passport KYC dataset, use the versioned manifest and release gates:

```bash
make benchmark-kyc \
  KYC_MANIFEST=/secure/kyc-eval/manifest.json \
  KYC_DATASET_ROOT=/secure/kyc-eval \
  KYC_REPORT=/secure/kyc-eval/reports/main.json
```

The KYC evaluator reports classification, acceptance/false-success,
exact/normalized field, complete-record, runtime, per-document, and
design/year/issuer/language/capture-quality slice metrics without copying
ground-truth values into its report. Required per-document slices fail manifest
validation when a declared variant is absent. See
[`benchmarks/KYC_DATASET.md`](benchmarks/KYC_DATASET.md) for the variant matrix
and annotation workflow.

`benchmark-data/` is ignored by Git. Never commit identity documents or
personal data. See [CONTRIBUTING.md](CONTRIBUTING.md) for fixture rules.

Accuracy evaluation uses **downloaded dataset documents only**. See the
[dataset evaluation report](benchmarks/ALL_DOCUMENTS_EVALUATION.md) for matched
accuracy, latency, API results and remaining failures.

The current sample has 62 images: 39 labelled positives across non-Indian
passport books, South Dakota licences, US passport-card fronts and W-9 forms,
seven negative controls, and 16 observations without field truth. Some source
datasets contain publisher-created synthetic/specimen documents; these are
identified in the [coverage map](benchmarks/DOCUMENT_DATASET_COVERAGE.md).
They are externally supplied images and labels, not project-generated fixtures.

```bash
.venv/bin/python -m benchmarks.public_data fetch-samples
.venv/bin/python -m benchmarks.public_data fetch-samples --manifest benchmarks/public_expansion_samples.json
.venv/bin/python -m benchmarks.multidoc_accuracy --output benchmark-data/public/current.json
.venv/bin/python -m benchmarks.http_accuracy --output benchmark-data/http/current.json
```

The [real HTTP evaluator](benchmarks/HTTP_EVALUATION.md) submits those same images
through the production server at one, two and four clients, checks PNG/JPEG/
image-only PDF inputs and hint/evidence options, and exercises batch, grouped
pages and queued jobs. Format conversions and repetitions do not add independent
people. Local HTTP timing is not a deployed-worker or serverless latency guarantee.

[Core CI](.github/workflows/ocr-evaluation.yml) and
[public HTTP CI](.github/workflows/ocr-http-public.yml) compare the same downloaded
samples, scorer, model files and environment across revisions. Correctness and
latency are separate gates; a regression pass can still have unmet absolute
targets. Locally generated image contracts and the agent-transcribed EAD specimen
are excluded from automatic accuracy evaluation and its headline results.

The [public dataset catalog](benchmarks/PUBLIC_DATASETS.md) and
[additional source review](benchmarks/ADDITIONAL_SOURCE_REVIEW.md) retain links
without downloading whole datasets. The bounded fetcher downloads only selected
images and labels with pinned checksums. **Only four supported profiles currently
have labelled dataset coverage. Real Indian passport and full Indian KYC accuracy
remain unmeasured.** Missing dataset samples remain explicit coverage gaps.
[Historical OCR results](benchmarks/PUBLIC_BASELINE.md) and
[passport recovery comparisons](benchmarks/MRZ_RECOVERY_FOLLOWUP.md) remain available.

## Website and docs

The website lives in [`web`](web) (Next.js and Fumadocs; docs pages are in `web/content/docs`). It is part of a pnpm
workspace with the npm package and the Cloudflare deployment, run by Turborepo:

```bash
pnpm install
pnpm dev          # website on http://localhost:3000
pnpm typecheck
pnpm lint
pnpm test         # JavaScript packages; use pnpm test:py for Python
pnpm build
```

## Privacy and security

Local Python and npm-local modes process documents on the same machine and do
not include telemetry or document storage. HTTP and Lambda modes transmit
documents to infrastructure controlled by the operator.

Read [PRIVACY.md](PRIVACY.md) before deploying and report vulnerabilities using
[SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE). Dependencies retain their own licenses; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
