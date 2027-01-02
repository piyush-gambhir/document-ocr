# Changelog

## 3.2.0 (2027-01-02)

- Read more Indian passport backs: with at least three readable labels, a file number no
  longer makes a back look like a driving licence. Backs that are upside down or sideways
  are turned and read once more, and blurry backs are read when at least three labels are
  clear. A value read with less than 0.7 confidence on a blurry page is left empty. With
  `include_evidence`, and in `/preview` and `/redact`, pages are not turned and blurry
  backs are still refused.
- A noisy photo that makes the barcode decoder fail no longer fails the scan.
- Match printed values to labels on tilted pages, and do not give an empty field the value
  of the next one.
- `issueDate` is empty unless it is a complete date between birth and expiry.
- Passports from India whose number has an impossible shape fail with
  `IMPLAUSIBLE_PASSPORT_NUMBER`. Allowed are `K1234567` and, on e-passports, `KA123456`.
- Optional second reader for passport code lines, off by default. Names have no check
  digit, and a surname that differs on the page only gives a warning. With the second
  reader a name that nothing confirms fails the scan, and `lowConfidence` is then false,
  so that no caller uses it. See HOSTING.md.
- Faster scans than 3.1.4: fewer repeated reads, threads that fit the CPU quota, PDF text
  read in bulk, and modules compiled when the image is built.

## 3.1.4 (2027-01-02)

- Replace the example values in code comments, docstrings and tests with made-up
  ones. Released from the code of 3.1.3, without the changes that were on main by then,
  so results are the same as in 3.1.3.

## 3.1.2 (2026-10-06)

- A photo rejected as `IMAGE_TOO_BLURRY` is scanned anyway when its bottom-page
  probe reads an MRZ with valid check digits, and gains the warning
  `BLUR_CHECK_OVERRIDDEN_BY_VALID_MRZ`. The gate scores sharpness over the whole
  frame, so a sharp passport filling part of a large photo (a 2160x3840 phone
  shot in production) was rejected although it reads completely. Back pages and
  unreadable images keep the rejection; other quality errors are unchanged.

## 3.1.1 (2026-10-05)

Latency fixes for scans that end in failure, measured against 3.0.0 on real
passport uploads. Outputs are unchanged on clean scans.

- MRZ band re-reads enlarge thin bands to a 576 px short side instead of the
  default 736. The default turned a 1600x150 band into a detector input larger
  than the whole page; 576 keeps the public benchmark's photographed-MRZ
  recovery (which fails at 400 px) at ~40% less detector work.
- Try the bottom-page probe before passport MRZ recovery. Back pages and pages
  whose probe already has a checksum-valid MRZ no longer pay for recovery.
- Bound optional recovery re-reads per scan with
  `DOCUMENT_OCR_RECOVERY_BUDGET_SECONDS` (default 5; `off` for no limit).
- The HTTP server's per-scan log lines (status, page type, confidence,
  processing time; never document text) now reach stderr.

## 3.1.0 — 2026-10-05

- Add country-aware experimental US profiles, AAMVA PDF417, TD1 card and visa MRZ
  extraction, I-94/W-9 fields, source evidence and a capability catalog.
- Add native PDF text, grouped pages with conflicts, batches, review/edit/export,
  raster redaction and optional encrypted persistent-server jobs/webhooks.
- Add portable deployment kits and npm init/doctor/deploy CLI for Cloud Run,
  Lambda/S3, Cloudflare Worker+Container and Compose/Caddy; include Terraform.
- Fix passport date/checksum/visual-field regressions, identifier boundaries,
  image decoding, request deadlines and SDK retry/lifecycle behavior.
- Strengthen private-image benchmark coverage gates and add US exact-field gates.
- Preserve legacy result blocks; new profiles remain experimental. See FEATURES.md
  and HOSTING.md for contracts, verification boundaries and pending work.


## 3.0.0 — 2026-07-27

### Non-passport document coverage

- Added conservative MGNREGA/NREGA job-card extraction for household,
  registration/validity, administrative-location, BPL/category, family, and
  repeating adult-member fields across English and selected Indian-script
  label variants.
- Added conservative National Population Register name-and-address-letter
  extraction for labelled resident, address, pincode, reference, and issue-date
  fields. Bare `NPR` acronyms are rejected without recognized issuer context.
- Added automatic classification, pipeline result blocks
  (`nregaJobCardFields`, `nprLetterFields`), and matching TypeScript contracts.

### Accuracy and failure semantics

- Non-passport scans now require a document-specific minimum field set and a
  conservative per-geometry OCR confidence gate before returning `success`;
  low-confidence regions are excluded before extraction, and partial or
  low-confidence results return `failure` with structured errors. The bundled
  HTTP server therefore returns `422` instead of `200` for partial KYC
  extractions.
- Added `identifierValid` for offline format/checksum results, semantic
  date/age checks, and conservative confidence caps. These checks do not claim
  document authenticity.
- Non-passport responses no longer expose raw classifier OCR through
  `probeText`, preventing secondary identifiers from leaking outside the
  extractor's documented field contract.
- Added optional KYC-only multi-model recognition through
  `DOCUMENT_OCR_KYC_LANGS`, leaving passport OCR model selection unchanged.
  Distinct script readings for the same text box are preserved, and readiness
  initializes all configured models. Invalid model names fail closed, and the
  npm local server now waits for `/ready` rather than liveness before accepting
  scans.
- Added a private KYC accuracy evaluator with a versioned manifest schema,
  per-document/per-field and complete-record metrics, false-success gates, and
  global plus document-specific design/year/issuer/language/capture-quality
  slice gates. Required per-document variants must have accepted-positive
  samples before evaluation can run.

Dedicated passport OCR modules (page classification, MRZ parsing, back-page
extraction, and passport validation) and passport-positive routing are unchanged
in this release. KYC OCR runs only when the passport probe is unknown or finds
no targeted text.

### Migration

- Consumers that construct `DocumentScanResult` values must add
  `identifierValid`, `missingRequiredFields`, `nregaJobCardFields`, and
  `nprLetterFields`.
- Treat HTTP `422` as a completed, fail-closed scan result and inspect its
  structured body; the JavaScript client already does this.

## 1.2.0 — 2026-06-07

### Multi-document support (additive, backward-compatible)
- New document-type router (`core/document_classifier.py`) detects passport,
  PAN, Aadhaar, driving licence, and voter ID from full-page OCR using keyword
  hints + identifier-format signals, then dispatches to a per-document extractor.
- New extractors: `pan_extractor`, `aadhaar_extractor` (front + back),
  `driving_licence_extractor`, `voter_id_extractor` — same TextRegion-in /
  dataclass-out shape as the existing passport extractors, reusing the
  `core/validator.py` spatial helpers. Each handles real-world layout variation
  (label above vs beside value, bilingual Hindi/English labels, OCR noise):
  - **PAN**: holder-type-aware PAN detection (never sliced from a date/DL no.),
    name-vs-father disambiguation across NSDL + e-PAN layouts.
  - **Aadhaar**: VID (16-digit) isolated from the 12-digit number, masked-Aadhaar
    handling (`aadhaarMasked` / `aadhaarLast4`), Hindi gender, name-above-DOB
    heuristic, back-page address/pincode. Adds `vid`, `aadhaarMasked`, `aadhaarLast4`.
  - **Driving licence**: dates disambiguated strictly by adjacent label (DOB vs
    issue vs validity), NT/TR dual validity (`validityDateTransport`), plus
    `relationName`, `bloodGroup`, `classOfVehicle`.
  - **Voter ID**: name-vs-relation disambiguation, relation typing
    (`relationType` = father/husband/mother), Hindi gender, DOB-or-age fallback.
- New identifier validators (`core/validators.py`): PAN format + holder-type
  char, EPIC format, DL format, and the **Verhoeff** checksum for Aadhaar.
- `core/validator.py` gains reusable `find_visual_value_right` and
  `find_label_value` helpers (cards lay values beside labels, not just below).
- **Output contract is purely additive.** Passport responses are unchanged;
  results now also carry `panFields` / `aadhaarFields` / `drivingLicenceFields` /
  `voterIdFields` (null unless that `documentType` matched). TS types extended
  accordingly. No existing key removed, renamed, or reshaped.

### TODO backlog cleared
- **Model-init error handling**: `core/ocr_engine.py` raises `OCRModelInitError`
  (`MODEL_INIT_FAILED`) instead of hanging when models can't load; the server
  reports it via `/ready` (503) and `/scan` (503), and a failed init is never
  cached so a later request can retry.
- **AWS Lambda**: `deploy/lambda/` (handler + `Dockerfile.lambda` + SAM
  `template.yaml`), matching the SDK's `mode: 'lambda'` payload.
- **Cloud Run**: `deploy/cloudrun/` (`service.yaml` + `deploy.sh` + `cloudbuild.yaml`).
- **Back-page accuracy**: state names are now normalised to canonical title case
  on every address-parsing path (not just the comma-tokenized one).
- **TypeScript SDK tests**: scan/retry-on-5xx/422-body/400-throw/timeout against a
  real ephemeral server, plus full `normalizeToBlob` / `normalizeToBase64` coverage.

### Tests
- 90 → 234 passing Python tests (each KYC extractor has deterministic
  TextRegion-fixture coverage across many layouts/edge cases); 12 → 24 TypeScript
  tests. Image-level accuracy remains dependent on a private evaluation dataset.

## 1.1.0 — 2026-04-25

### Detection robustness
- `_detect_document` now sanity-checks the 4-corner approximation (≥30% image
  area, convex, aspect 0.5–3.0). Previously a noise contour from page perforations
  could be returned as the document boundary and silently warp the page into
  a useless strip during perspective correction. Affected images that fill
  the frame (flat scans without surrounding background).
- `preprocess` validates the perspective-corrected output area; if the warp
  collapses the image to <50% of input it is discarded and the raw image is
  used instead. Defense in depth.
- Pipeline failure path no longer hardcodes `pageType: "passport_biodata"`
  when zero text is detected — returns `pageType: "unknown"` instead.

### Back-page extraction accuracy
- New `find_label_row_left_edge` helper: value lookup uses the leftmost edge
  of the bilingual label *block* (Hindi + English / Arabic + English /
  Cyrillic + English etc.), not just the English region. Conservative
  absorption (≤5 alphanumeric chars) prevents accidental capture of values
  from adjacent fields in multi-column layouts.
- `_collect_multiline_value` is now row-aware — stop labels in adjacent
  columns are recognised, and Hindi-script noise rows are filtered out of
  collected addresses.
- New `_extract_old_passport_row`: Indian passport renewal information sits
  under a single compound label (`Old Passport No. with Date and Place of
  Issue`) covering three columnar values. The new extractor classifies them
  by content shape (passport-number regex, date regex, remaining text). Uses
  `re.fullmatch` so a long file number like `DL1234567890123` cannot have
  `L1234567` sliced out of it as a passport number.
- `_parse_address` adds a comma-tokenized scan that recognises state names
  (and 2-letter codes) anywhere in the address — populates `city` and `state`
  for formats like `"NEW EXAMPLE NAGAR,DELHI,INDIA"`. State output is
  normalised to canonical title case.

### Tests
- 80 → 90 passing Python tests. New: quad plausibility, document-detection
  edge cases, preprocess fallback when no boundary is found, bilingual-label
  prefix handling, multi-column adjacent-value resistance, full Indian
  back-page integration test, 3-column old-passport row, file-number / passport-
  number disambiguation, comma-tokenized address parsing.
- TypeScript suite (12 tests) passes — no SDK shape changes.

### Output contract — same field names, more fields populated
On Indian passport back pages, these previously-`null` fields now populate
when the source data is present:
- `backPageFields.city`
- `backPageFields.state` (canonical title case, e.g. `"Delhi"`)
- `backPageFields.oldPassportDateOfIssue`
- `backPageFields.oldPassportPlaceOfIssue`

No fields removed, renamed, or changed shape. Consumers do not need to
adjust types.

## 1.0.0
- Initial release with RapidOCR-based pipeline, biodata + back-page support.
