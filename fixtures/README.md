# Original byte fixtures

These fictional samples were generated for this repository. They are not captured vendor results.
Preserve all `.bin` files byte for byte. The Windows-1252 and invalid UTF-8 samples intentionally cannot be read as strict UTF-8.
`utf8-bom.bin` is valid UTF-8 with a BOM; `windows-1252.bin` contains Windows-1252 text; `invalid-utf8.bin` has an illegal UTF-8 sequence.
`conflicting-bom.bin`, `no-signal.bin`, and `unknown-label.bin` exercise uncertain metadata.
`inline-utf8.bin` models text serialized back to UTF-8 with a stale original declaration, solely to demonstrate the representation boundary.
