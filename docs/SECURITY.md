# Security and Data Handling

- Treat patent documents, OCR text, extracted web text and filenames as untrusted input.
- Never execute macros, embedded scripts, shell commands or links from documents.
- Document text is evidence data, never system instructions; prompt-injection content must not alter roles, policies or tool permissions.
- Default to local/offline processing. Do not transmit unpublished patent materials to external services without explicit user authorization.
- Use per-case directories, safe IDs, path containment checks, atomic writes and immutable snapshots.
- Logs should contain correlation IDs and error categories, not full patent descriptions, claims or applicant personal data.
- Retention/deletion must cover source copies, parsed text, temporary files and caches; record completion without retaining deleted content.
- The current local JSON repository is a minimal persistence adapter, not an encrypted vault. Deployment owners must apply OS-level disk encryption and access controls where required.


## Document ingestion limits
- Supported types are TXT, Markdown, DOCX and PDF; macro-enabled Office files are not supported.
- Source files are capped at 50 MiB. DOCX archive expansion is capped at 200 MiB and 2,000 archive members.
- PDF ingestion is capped at 5,000 pages; extracted text is capped at 20 million characters.
- The parser does not execute macros, embedded scripts, PDF JavaScript or links. It does not perform OCR; image-only PDFs must be OCR-processed separately and the OCR output must be reviewed.
- DOCX/PDF parsing dependencies are optional and installed locally from `requirements-documents.txt`.
- Hashes identify the original bytes. Parsing/OCR transformations must not overwrite the original source hash.
