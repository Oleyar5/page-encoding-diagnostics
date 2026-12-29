### TL;DR

- Encoding diagnostics describe the bytes your program received; they do not prove a page's original network encoding.
- A byte order mark, a declared charset, and a strict decode result are separate signals that can disagree.
- The tool preserves byte files, reports uncertainty, and never repairs text or guesses an original encoding automatically.
- The original seven-file demonstration passes two explicit cases and sends five ambiguous or invalid cases to review.

## Start with the returned representation

Page encoding diagnostics should begin by identifying which representation reached the decoder. A displayed accent can become mojibake during page delivery, service processing, JSON serialization, SDK handling, or a later file write. Inspecting the final bytes can narrow a failure without reconstructing every preceding transformation.

The scenario here is a fictional archive ingestion job. Some returned files contain UTF-8 with a byte order mark, one declares Windows-1252, and others contain invalid sequences or conflicting metadata. The pipeline preserves each file, identifies explicit signals, attempts bounded strict decoding, and writes a diagnostic report. It does not publish corrected archive text.

The phrase “returned bytes” is deliberate. A stored service response may have been transformed before the SDK retrieves it. Even a byte-preserving storage download does not certify the original website's wire representation. Keep that distinction in incident notes and downstream data contracts.

## Separate declarations from successful decoding

Encoding declarations tell a consumer what a producer says the encoding is. Strict decoding tests whether a particular decoder accepts the observed bytes. A successful UTF-8 decode alone does not identify an original encoding: ASCII-only content, for example, is compatible with multiple encodings.

The [Python codec interface](https://docs.python.org/3.12/library/codecs.html) defines codec lookup and strict error behavior. This tool calls strict decoders and records the failing byte range when a `UnicodeDecodeError` occurs. Replacement and ignore error handlers are deliberately absent, so an invalid byte cannot silently disappear from the evidence.

The [HTML encoding algorithm](https://html.spec.whatwg.org/multipage/parsing.html#determining-the-character-encoding) includes rules beyond this diagnostic script. The script does not implement browser encoding sniffing. Its limited declaration scanner searches ASCII-compatible meta tags within the first four KiB, and an optional manifest field carries a separately observed charset. UTF-16 or unusual markup can require manual inspection outside that scan.

The supported decoder allowlist covers the explicitly handled Unicode forms, Windows-1252, ISO-8859-1, and ASCII. Unknown labels and codecs outside that list remain review cases. A declaration is never treated as permission to invoke an arbitrary Python codec transformation.

## Install without touching your source files

The prerequisites are Python 3.10 or newer, a terminal, and authorized local byte files. Offline diagnostics require no API key. Optional collection requires your own valid `NSTDATA_API_KEY`, service access, and an authorized public HTTPS page. Authenticated service collection was not run for this publication package.

Run the following commands from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Keep `fixtures/*.bin` unchanged. Some files intentionally cannot be opened with strict UTF-8, and a text editor may replace or normalize their bytes when saving. The fixture README explains each original sample. These are locally constructed diagnostic cases rather than captured service output.

The requirements include the pinned collection SDK and parser dependencies used by the companion collection tests. The byte diagnosis itself uses standard Python codec facilities. A fresh output directory keeps previous reports available for comparison.

## Inspect BOMs before choosing an explicit decoder

A byte order mark supplies one explicit signal at the start of a file. The script checks longer UTF-32 signatures before UTF-16 signatures so shared prefixes do not cause a shorter match. A UTF-8 BOM selects the signature-aware UTF-8 decoder only when the other available signals agree.

The tool then compares recognized declarations. A BOM that conflicts with a meta charset sends the observation to review. Multiple declarations that normalize to different supported codecs also require review. A missing declaration with no BOM stays uncertain even if the UTF-8 diagnostic attempt succeeds.

Strict decode results appear separately from the chosen decoder. The Windows-1252 fixture, for example, fails its UTF-8 diagnostic attempt but passes its explicit declared decoder. That case can pass the local policy without claiming the bytes were originally emitted by a particular server in Windows-1252.

```bash
python encoding_check.py demo --out runs/demo
```

The original fixture summary is:

```text
{"pages": 7, "passed": 2, "review": 5}
```

The [committed diagnostic report](examples/demo/report.md) links the result to the original demonstration. Its JSON companion contains byte counts, hashes, BOMs, declarations, decoder outcomes, and issue messages. No decoded replacement file is generated.

## Keep uncertain observations outside accepted text

An uncertain observation needs review before a downstream process chooses a decoder. The invalid UTF-8 fixture retains its failing byte position. The conflicting-BOM fixture preserves both signals. The unknown-label fixture remains unknown, and the no-signal fixture remains ambiguous.

The normal command communicates review through its exit status:

```bash
python encoding_check.py diagnose --manifest fixtures/manifest.json --out runs/review
```

The supplied fixture returns 2 because five pages require review. A fully accepted report returns 0. The demo command returns 0 when the demonstration workflow completes, including its intentional review examples.

The input policy allows ten pages per manifest and two MiB per file. Manifest paths must remain within the manifest directory. Failed, unknown, or truncated observations are withheld before decoding. New output directories are mandatory; neither a source binary nor an existing report is overwritten.

## Preserve the SDK representation boundary

Optional Nstdata collection requests `rawData` and stores the bytes returned by the SDK. The [Nstdata Python SDK overview](https://docs.nstdata.io/docs/sdks/python/overview?utm_source=github-post&utm_content=page-encoding-diagnostics) describes the client, and the [SDK usage guide](https://github.com/nstdata-ai/crawl-py/blob/main/docs/guide.md) covers returned content and storage references. The pinned SDK represents inline `rawData` JSON text as UTF-8 bytes; a `rawDataRef` getter retrieves storage bytes instead.

The collector records that distinction. For SDK version 1.0.1 it inspects the already-populated internal raw-data cache before invoking the getter, because the public result model does not expose the inline JSON field directly. That version-sensitive integration is covered by a real SDK test, including a response containing both inline text and a reference. Recheck it before upgrading the SDK.

An inline result is always a review case for original-byte diagnosis. A stale HTML charset can describe an earlier representation while the SDK has already encoded the returned text as UTF-8. Decoding those serialized bytes as the stale charset would create another transformation, not recover missing wire evidence.

The following command requires a valid key and an authorized target; authenticated service collection remains unrun. Set the key only in your local environment.

```bash
python encoding_check.py collect --url https://example.com/ --out captures/archive
```

The collector writes `page.bin`, `capture.json`, and a diagnostic manifest when content is available. Inspect the capture status, then use `diagnose` with `captures/archive/manifest.json` and a new output directory. Add `--declared-charset` to collection only when you have separately observed that declaration; the script does not invent an original response header.

## Reproduce the diagnosis before changing a decoder

Reproduction should use the unchanged byte file and its observation metadata. The collection helper submits a single task, reads required references, and leaves failures for inspection without automatic task resubmission.

```bash
python -m unittest discover -s tests -v
```

The tests exercise strict failures, ambiguous ASCII, conflicting labels, BOM precedence, immutable binary fixtures, and the real SDK against fictional loopback HTTP responses. Preserve only authorized evidence, and keep private archive contents and keys out of public commits. Choose a decoder only after the report's scope fits the downstream use.

## FAQ

**Q: Does UTF-8 success prove that a page was originally UTF-8?**

No. Successful decoding describes compatibility with the returned bytes. It does not establish the original encoding or prior transformations.

**Q: Why retain invalid UTF-8 files in the repository?**

Invalid files are intentional regression fixtures. Their exact bytes verify that the diagnostic tool reports failures without silently repairing evidence.

**Q: Can the tool automatically fix mojibake?**

No. The tool reports signals and decoder outcomes. Repair requires separate evidence about the transformations that occurred.

**Q: Are rawDataRef bytes guaranteed to be original website bytes?**

No. A storage reference preserves the downloaded storage representation in this workflow. Processing before storage remains outside this diagnostic claim.

**Q: Can the workflow run without a service key?**

Yes. The byte inspector, original fixtures, reports, and loopback SDK tests run without a real service key. Only optional collection needs credentials.
