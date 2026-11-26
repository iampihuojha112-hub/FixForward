# Document assistant (RAG)

Flow: upload PDF/DOCX/TXT (admin) -> store in `documents/<org-id>/...` -> extract text -> chunk (180 words, 30 overlap, page kept)
-> embed (`intfloat/multilingual-e5-small`, 384 dims) -> save in `document_chunks` -> question -> vector + keyword search (`match_chunks`)
-> fuse (RRF) -> LLM answers only from those chunks -> sources shown.
- Only admins can read chunks (RLS). Deleting a document deletes its chunks and embeddings.
- Retrieved text is wrapped as untrusted reference material in the prompt. This reduces prompt-injection risk but cannot remove it.
- **Versions:** uploading a file with the same name creates version 2, 3, ... When the new version is indexed, older versions stop being searchable (marked "Replaced"). **Re-index** re-reads the stored file and rebuilds its chunks.
- **Scanned PDFs:** with `OCR_ENABLED=true` and `pip install pytesseract pypdfium2` plus the tesseract program (with English, Hindi, Kannada language data), pages are read by OCR. Otherwise the upload is marked `failed` with instructions (or run `ocrmypdf in.pdf out.pdf` first). Only the "OCR unavailable" message is tested; OCR itself has not been run.
- Multilingual quality of the embedding model on Kannada is UNTESTED. Build 20-50 real questions and run:
  `python ml\rag\evaluate.py --docs DOCS_FOLDER --queries queries.json --embed-models intfloat/multilingual-e5-small`
  It reports recall@K, precision@K, MRR and latency for retrieval only.
- **Answer checks (heuristic):** save real answers with their retrieved chunks as JSON lines and run `python ml\rag\faithfulness.py --answers answers.jsonl`. It checks that cited source numbers exist, how much of each answer sentence is supported by the chunks (word overlap), and whether the assistant abstains when it should. These are cheap checks, not proof of faithfulness; read samples yourself. Never run on real answers yet.
- **Assistant features:** ask (admin: documents + open alerts; reporter: guidance), summarize a report, summarize a location/category over N days, draft a maintenance report, improve a description, explain a status. Counts, dates and locations given to the AI are computed in code from your records. None has been run against a real provider.
