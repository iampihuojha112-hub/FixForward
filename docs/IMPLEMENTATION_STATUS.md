# FixForward: implementation status (version 3, after the full audit and the follow-up fixes)

Written from the actual code, tests and commands run in the build sandbox. Where something was **not** run, it says so.

## 0. How to read the statuses
Statuses you asked for:
- **FULLY IMPLEMENTED**: complete, and the thing it needs to run is accounted for (usually pure logic with tests).
- **PARTIALLY IMPLEMENTED**: some of it exists, important parts are missing.
- **CODED BUT NOT VERIFIED**: the code exists but has not run in its real environment (Supabase, browser, GPU, AI provider).
- **NOT IMPLEMENTED**: missing.
- **REQUIRES MY ACTION**: depends on your credentials, datasets, training or external setup.

Evidence layers (kept apart on purpose):
- **A** = written in code.
- **B1** = unit tests (backend, ML, frontend) run in the sandbox.
- **B2** = SQL tests on real PostgreSQL 16 + pgvector with a **small stand-in** for Supabase's `auth` and `storage` objects (`database/tests/supabase_stub.sql`). This is **not Supabase**.
- **B3** = "live stack": real FastAPI backend -> **real PostgREST** -> that Postgres, with real signed tokens (`database/tests/run_live_stack_tests.sh`). Still **not Supabase**: Supabase Auth (GoTrue), Storage API and the gateway are not exercised.
- **C** = tested against real external services (a real Supabase project, a real AI provider, real GPU training). **Nothing has reached layer C yet.**
- **D** = needs you.

## 1. Checks actually executed (final run, this delivery)
| Check | Result |
|---|---|
| Migrations 001 to 006, in order, on a fresh database | all applied, no error (B2) |
| SQL behaviour tests (isolation, roles, triggers, audit, storage rules, vector search, onboarding, resolution summary, model selection) | 73 checks passed (B2) |
| Live-stack scenarios: both journeys through real API + PostgREST + Postgres, plus direct PostgREST attacks with other users' tokens | 16 scenarios passed (B3) |
| Backend unit + API-permission tests, **with the pinned versions in requirements.txt** | 47 passed (B1) |
| ML script tests (VOC converter, leak-free split, duplicate evaluation, Faster R-CNN helpers, faithfulness heuristics, YOLO/torchvision experiment schema) | 7 passed (B1) |
| Frontend: TypeScript check, 15 unit tests, production build (25 routes), server render of every page in en/hi/kn | passed |
| `scripts/contract_check.py`: every frontend API call matches a backend route; request fields match backend schemas | 77 calls, 64 routes, 0 mismatches, 0 backend routes without a screen |
| `scripts/i18n_key_check.py`: every translation key used exists | 356 lookups, 0 missing |
| Translations | 309 keys in each of English, Hindi, Kannada, 0 missing |
| Ruff (syntax errors, undefined names, unused imports) | clean |

**Not run (cannot be run here):** a real Supabase project (login, sign-up, password-reset link, Storage uploads/signed URLs), any browser (so no page has ever been *seen*), Playwright journeys (`frontend/e2e`, written, never run), GPU/PyTorch/ultralytics training and inference, sentence-transformers embeddings, any LLM provider, OCR, Docker, email.

## 2. Bugs this audit found and fixed
1. Sign-up never created a profile (name and language were lost). Now a database trigger does it.
2. Any member could read **every** evidence photo of the organization if they knew the path. Storage rules now allow only the report's reporter or an organization admin.
3. A report/assignment/etc. could point at another organization's category, location or report. Same-organization triggers now block that.
4. Reporters could never see computer-vision results after submitting. Added `POST /reports/{id}/analyze` and reporter read rights on their own detections.
5. Reporters could not see their own photos (only a file name). Now shown through signed URLs.
6. Re-running duplicate analysis crashed with a database conflict (found by the live-stack test). Fixed with `on_conflict`; analysis is idempotent.
7. Changing only a priority override **reason** was not audited (found by the live-stack test). Audit trigger fixed.
8. Audit trail depended on one API route. It is now written by database triggers on every important table.
9. Language was never re-applied at login. It now syncs from the saved profile.
10. Analytics showed raw IDs and had no filters. Now names, filters (date, category, location, priority, status), backlog and distributions.
11. Notification text was English only. Now built from the notification kind in the selected language.
12. English text hard-coded in several screens. Translated (see remaining items in section 7).
13. Health page said "background jobs: healthy" without measuring. Now says what it really is.
14. Earlier tests ran on unpinned library versions. Now run in a venv with the exact pinned versions.
15. In version 1, two security rules referred to the wrong table's column; fixed earlier and now covered by tests.
16. `Faster R-CNN / SSD` were missing; now implemented (see 3.7).
17. Follow-up (v3): added a screen to edit a location, a resolution-summary field that the reporter can read (database column + audit), and a "selected model" marker (one per organization, enforced by a database index).

## 3. Feature matrix
Columns: status, where the code is, evidence, what is missing or what completes it.

### 3.1 Architecture, tenants, roles
| Requirement | Status | Where | Evidence | Missing / to complete |
|---|---|---|---|---|
| Exactly two roles (Reporter, Administrator); no third login role | CODED BUT NOT VERIFIED | `002_rls.sql`, `core/auth.py` | B1, B2, B3 | Real Supabase sign-in (D) |
| Organization onboarding: create org, join by invite code, rotate code, edit profile/type | CODED BUT NOT VERIFIED | `orgs.py`, `onboarding`, `settings` pages | B2, B3 (02, 14) | UI never seen in a browser |
| Not campus-specific; 6 organization types; no hard-coded campus entities | FULLY IMPLEMENTED | schema, landing copy | review + B2 | none |
| Configurable hierarchy (site/building/floor/room/area/asset, parent), add, edit, delete | CODED BUT NOT VERIFIED | `locations` table, settings tree with inline edit | B3 (14) | UI untested |
| Org-specific categories (3-language names, weight, risk group) | CODED BUT NOT VERIFIED | `orgs.py`, settings | B3 (14) | UI untested |
| Tenant isolation (RLS + backend check + org-scoped storage paths) | CODED BUT NOT VERIFIED | `002`, `005` | **strongest evidence**: B2 (62 checks) and B3 including direct PostgREST calls with other users' tokens | Real Supabase RLS + Storage API (C). Run `run_db_tests.sh` equivalent on your project and the Playwright journeys |
| Same-organization integrity of references | CODED BUT NOT VERIFIED | `005` triggers | B2, B3 (05, 14) | C |
| Organization-specific AI context and documents | CODED BUT NOT VERIFIED | `ai.py`, `match_chunks` | B2 (retrieval isolation) | LLM/embeddings never run (C) |

### 3.2 Reporter capabilities
| Requirement | Status | Where | Evidence | Missing |
|---|---|---|---|---|
| Register, log in, password recovery, set-new-password page | CODED BUT NOT VERIFIED | `register`, `login`, `forgot`, `reset-password` | profile trigger B2/B3 | Supabase Auth flow never run; the reset link behaviour must be tried once (C) |
| Profile + preferred language, remembered across sessions/devices | CODED BUT NOT VERIFIED | `profile`, `session.tsx`, `LangSwitch` | API B3 (15); SSR of 3 languages | cookie + profile sync never seen in a browser |
| Submit report: title, description, category, location, severity, safety flag | CODED BUT NOT VERIFIED | `reports.py`, `reporter/new` | B3 (04, 05), validation B1 | UI untested |
| Coordinates on the form (+ "use my location"); location coordinates inherited | CODED BUT NOT VERIFIED | `reports.py`, form | inheritance B3 (04); pair rule B1/B2 | browser geolocation untested |
| Photo upload as evidence | CODED BUT NOT VERIFIED | form, `report_evidence`, storage rules | storage rules B2; evidence API B1/B3 | **Supabase Storage upload and signed URLs untested (C)** |
| See CV results for own report | CODED BUT NOT VERIFIED | `analyze` endpoint, `EvidenceImage` | "not configured" path B1/B3; reporter read rights B2 | no model exists; no detection has ever been produced (D) |
| Track status, history, notifications (localised) | CODED BUT NOT VERIFIED | detail page, `notifications` | triggers B2/B3; text builder B1 | UI untested |
| Answer an information request | CODED BUT NOT VERIFIED | `reporter_respond`, detail page | B2, B3 (09) | UI untested |
| Add more evidence | CODED BUT NOT VERIFIED | detail page | rules B2 | Storage (C) |
| Request reopen of a resolved report | CODED BUT NOT VERIFIED | `reporter_reopen` | B2, B3 (09) | UI untested |
| View resolution information (status history, admin's "what was done" summary, repair photos) | CODED BUT NOT VERIFIED | detail page, `006` | B2 (summary visible to own reporter only, audited), B3 (16) | UI untested. Admin maintenance notes stay admin-only by design |
| Reporter sees duplicate suggestions | NOT IMPLEMENTED (by design) | | | Duplicates are shown to admins only, so one reporter never sees another's text. This differs from "view duplicate suggestions where applicable" in your journey list |
| Reporter cannot see other reporters' reports | CODED BUT NOT VERIFIED | RLS | B2, B3 (06) incl. direct PostgREST | C |

### 3.3 Administrator capabilities
| Requirement | Status | Where | Evidence | Missing |
|---|---|---|---|---|
| View/search/filter/sort/paginate all reports (date, category, location, priority, status) | CODED BUT NOT VERIFIED | `reports.py`, `Filters.tsx`, admin reports | all filters B3 (08) | UI untested |
| Review report, photos, CV results | CODED BUT NOT VERIFIED | detail page | B3 for data | UI/Storage (C) |
| Duplicate suggestions + admin decision (never auto-merged) | CODED BUT NOT VERIFIED | `analysis.py`, detail page | algorithm B1; storage/decision B3 (07) | Automatic run **at submission** only if you set the optional service key; otherwise it runs when an admin opens the report |
| Explainable priority; admin override with reason; re-score without overwriting | CODED BUT NOT VERIFIED | `priority.py`, `analysis.py` | logic B1 (FULLY tested); override and audit B3 (10) | UI untested |
| Change status, request info, assign, record notes | CODED BUT NOT VERIFIED | detail page | B3 (09) | UI untested |
| Upload repair evidence | CODED BUT NOT VERIFIED | detail page | rules B2 | Storage (C) |
| Resolve / verify / reopen | CODED BUT NOT VERIFIED | detail page | B3 (09) | UI untested |
| Assignments page | CODED BUT NOT VERIFIED | `assignments` page | B3 (09) | UI untested |
| User management (list, role change, remove, last-admin protection) | CODED BUT NOT VERIFIED | `users` page, `005` | B2, B3 (13) | UI untested. No email invitations; no "suspend" |
| Category and location management | CODED BUT NOT VERIFIED | settings | B3 (14) | see 3.1 for location editing |
| Audit history screen (database-written) | CODED BUT NOT VERIFIED | `audit` page, `005` | B2, B3 (10) | UI untested |
| Analytics with filters, backlog, distributions, risk count | CODED BUT NOT VERIFIED | `ops.py`, dashboard | B3 (12), B1 | charts never seen |
| Organization settings | CODED BUT NOT VERIFIED | settings | B3 (14) | UI untested |

### 3.4 Recurring infrastructure risk (signature feature)
| Requirement | Status | Evidence | Missing |
|---|---|---|---|
| Detection (same place, related categories, window, threshold; coordinates fallback; trend) | FULLY IMPLEMENTED | B1 (5 tests), B3 (11) | Real-world thresholds need your tuning |
| Alerts with explanation, supporting reports, location, suggested inspection, status workflow, admin notification | CODED BUT NOT VERIFIED | B2 (notification trigger), B3 (11) | UI untested |
| Dashboard: counts, hotspots, weekly category trend, map with filters | CODED BUT NOT VERIFIED | B3 (11) | Map tiles need internet; never rendered |
| Not claiming causes / guaranteed failure | FULLY IMPLEMENTED | wording tests B1 | none |

### 3.5 Duplicate detection, priority
| Requirement | Status | Evidence | Missing |
|---|---|---|---|
| Methods compared (TF-IDF word/char, sentence-transformer) with P/R/F1, P@K, MRR | CODED BUT NOT VERIFIED | `ml/duplicate_detection/evaluate.py`, B1 on **synthetic** sample only | REQUIRES MY ACTION: real labelled pairs. Live method is character TF-IDF + metadata; `evaluation_version` stays "unevaluated" until you run it |
| Rule-based explainable priority (not called ML) | FULLY IMPLEMENTED | B1 | none |

### 3.6 Generative AI and RAG
| Requirement | Status | Evidence | Missing |
|---|---|---|---|
| Upload PDF/DOCX/TXT, validation, org-scoped storage, text extraction, chunking, embeddings, vector store, retrieval, source references | CODED BUT NOT VERIFIED | extraction/chunking/fusion B1; retrieval isolation B2 | **The upload-to-index pipeline has never run end to end** (needs Storage + sentence-transformers): REQUIRES MY ACTION |
| Document versioning (new version replaces older ones in search), re-index, delete (cascade) | CODED BUT NOT VERIFIED | `ai.py`, `knowledge` page; cascade B2 | untested end to end |
| OCR for scanned PDFs | CODED BUT NOT VERIFIED | `documents.py` | only the "OCR unavailable -> clear instructions" path is tested (B1); needs tesseract + pytesseract + pypdfium2 |
| Hybrid keyword+vector retrieval | CODED BUT NOT VERIFIED | `match_chunks` B2, RRF B1 | keyword ranking only reranks the top vector candidates |
| Multilingual retrieval | REQUIRES MY ACTION | evaluation script exists | quality on Hindi/Kannada unknown; run `ml/rag/evaluate.py` |
| Retrieval evaluation (recall@K, precision@K, MRR, latency) | CODED BUT NOT VERIFIED | B1 (metric code) | needs your documents and queries |
| Answer faithfulness evaluation | PARTIALLY IMPLEMENTED | `ml/rag/faithfulness.py`, B1 | **heuristic only** (citation validity, word-overlap groundedness, abstention). No LLM judge, never run on real answers |
| Assistant (admin: documents + open alerts; reporter: guidance) | CODED BUT NOT VERIFIED | B1/B3 for the "provider not configured" error and permissions | needs LLM key (D). Never produced a real answer |
| Issue summary, location summary, maintenance report draft, improve description, explain status | CODED BUT NOT VERIFIED | `records.py`, `ai.py` | facts are computed in code; prompts built; B1/B3 test requests + "no provider" errors; real output untested |
| Prompt-injection defence (documents as untrusted data) | PARTIALLY IMPLEMENTED | prompt design | reduces risk, cannot be proven; no red-team test |
| Rate limiting | PARTIALLY IMPLEMENTED | `ratelimit.py` | in-memory, single process |

### 3.7 Computer vision pipeline
| Requirement | Status | Where | Evidence | Missing |
|---|---|---|---|---|
| Annotation conversion (VOC to YOLO), never inventing classes | FULLY IMPLEMENTED | `voc_to_yolo.py` | B1 | You must supply the class map |
| Leak-free reproducible split (exact + near-duplicate grouping, manifest, seed) | FULLY IMPLEMENTED | `make_splits.py` | B1 | none |
| YOLO training (resume, early stop, seed, config, experiment JSON) | CODED BUT NOT VERIFIED | `train.py` | never run | REQUIRES MY ACTION: ultralytics + data |
| YOLO evaluation (P, R, mAP50, mAP50-95, speed, size, curves) | CODED BUT NOT VERIFIED | `evaluate.py` | never run | same |
| **Faster R-CNN and SSD** training, evaluation, checkpoint (`best.pth` + `model.json`), backend inference | CODED BUT NOT VERIFIED | `train_torchvision.py`, `cv.py`, `configs/example_torchvision.yaml` | B1 on label reading, IoU, precision/recall, experiment-schema compatibility with YOLO and `compare.py`/`register_model.py`/`cv.status()` | **The torch parts have never run** (no PyTorch here). REQUIRES MY ACTION |
| Model comparison table + chart + training duration, real data only | CODED BUT NOT VERIFIED | `models` page, `register_model.py` | API B3 (15) | empty until you import real experiment JSON |
| States candidate / configured / training / trained / evaluated / deployed, plus one "selected" model per organization | PARTIALLY IMPLEMENTED | `model_registry`, `006`, models page | B2 (one selected, org isolation), B3 (16) | States are set by import; there is no live "training" status. Selecting records your choice only; using a model for analysis still means setting `CV_MODEL_PATH` |
| Inference endpoint: validation, version, boxes, errors, honest "not configured" | CODED BUT NOT VERIFIED | `cv.py` | error paths B1/B3 | no model has ever produced a prediction |
| Model trained? | **NO** | | | Nothing has been trained. REQUIRES MY ACTION |
| Dataset facts (CUBIT, MBDD2025, NYC311, Quora) | REQUIRES MY ACTION | | none verified | I have not seen any dataset |

### 3.8 Multilingual, notifications, analytics, health, security
| Requirement | Status | Evidence | Missing |
|---|---|---|---|
| English, Hindi, Kannada across the product | PARTIALLY IMPLEMENTED | 301 keys x3, parity + key-usage checks, SSR in 3 languages | Server error messages, AI answers' disclaimers from the API, health diagnostic notes and the `Computer Vision model is not configured or loaded.` message are English (the last one is the exact text your prompt requires). Hindi/Kannada were written by me: **native review needed (D)** |
| Fonts for all three scripts | CODED BUT NOT VERIFIED | | loaded from Google Fonts at run time; never seen rendered |
| Notifications (in-app), localised by kind | CODED BUT NOT VERIFIED | B2, B3, B1 | **Email: NOT IMPLEMENTED** (health page says so). "Relevant system failures" notifications to admins: NOT IMPLEMENTED |
| System health page (real states, no secrets) | CODED BUT NOT VERIFIED | B1, B3 | none |
| Rule-based security: JWT check, roles, RLS, storage rules, CORS, input validation, error masking, no service key by default | CODED BUT NOT VERIFIED | B1, B2, B3 | Real Supabase tokens: projects using asymmetric signing keys need a code change (see TROUBLESHOOTING) |
| Landing page + premium design | CODED BUT NOT VERIFIED | build + SSR | **never viewed in any browser or phone**; visual quality unknown |
| Accessibility (labels, focus, reduced motion, keyboard) | CODED BUT NOT VERIFIED | | no audit run |
| Docker, CI, setup script | CODED BUT NOT VERIFIED | | never executed |

## 4. User journeys
Labels: **API+DB tested** = exercised through the real API, PostgREST and Postgres (B3). **UI untested** = the screen exists and type-checks but no browser has driven it. **Storage untested** = involves Supabase Storage / Auth.

**Reporter**
| # | Step | State |
|---|---|---|
| 1-2 | Register, log in | Implemented in code; Supabase Auth untested (D). Profile creation tested (B2/B3) |
| 3 | Create or join organization | API+DB tested; UI untested |
| 4 | Submit report with image | Report part API+DB tested; **image upload Storage untested** |
| 5 | View submitted report | API+DB tested; UI untested |
| 6 | View CV results | "not configured" path tested; real results impossible until you train a model |
| 7 | Duplicate suggestions | Not shown to reporters, by design |
| 8 | Track status and updates | API+DB tested; UI untested |
| 9 | Answer an information request | API+DB tested; UI untested |
| 10 | Add evidence | Rules tested (B2); Storage untested |
| 11 | Request reopening | API+DB tested; UI untested |
| 12 | Notifications | triggers tested; text builder tested; UI untested |
| 13 | Resolution details | API+DB tested (summary, history, repair photos); UI untested |

**Administrator**
| # | Step | State |
|---|---|---|
| 1-3 | Log in, dashboard, incoming reports | Auth untested; analytics + lists API+DB tested; UI untested |
| 4 | Review details and images | data tested; images need Storage |
| 5 | CV results and duplicates | duplicates API+DB tested; CV untestable without a model |
| 6-7 | Priority score, change priority/status | API+DB tested; UI untested |
| 8 | Request more information | API+DB tested |
| 9 | Assign people/teams | API+DB tested |
| 10 | Record inspection/repair progress | notes API+DB tested |
| 11 | Upload repair evidence | Storage untested |
| 12 | Resolve and verify | API+DB tested |
| 13 | Analytics | API+DB tested; charts never seen |
| 14 | Recurring problems | API+DB tested |
| 15 | Users, locations, categories, org settings | API+DB tested; UI untested |
| 16 | Documents, RAG, assistant | validation and permissions tested; **indexing and answers never ran** |
| 17 | Audit history, system health | API+DB tested; UI untested |

**No end-to-end journey has been driven through a browser.** `frontend/e2e/journeys.spec.ts` is ready for that (see TESTING.md).

## 5. Your list of previously missing items, rechecked
| Item | Now |
|---|---|
| Faster R-CNN and SSD | CODED BUT NOT VERIFIED (torch parts never run) |
| Browser end-to-end tests | PARTIALLY IMPLEMENTED: Playwright specs written, never run |
| Email notifications | NOT IMPLEMENTED (optional in your prompt; health page says "not configured") |
| Set-new-password page | CODED BUT NOT VERIFIED |
| User management | CODED BUT NOT VERIFIED (API tested) |
| Category management | CODED BUT NOT VERIFIED (API tested) |
| Audit history | CODED BUT NOT VERIFIED (database-written, API tested) |
| Reporter reopen / provide requested info | CODED BUT NOT VERIFIED (database functions tested) |
| Repair photo upload | CODED BUT NOT VERIFIED (Storage) |
| Document versioning and re-index | CODED BUT NOT VERIFIED (never ran end to end) |
| OCR | CODED BUT NOT VERIFIED (only the unavailable path tested) |
| Issue summarization | CODED BUT NOT VERIFIED (no provider ever called) |
| Maintenance report generation | CODED BUT NOT VERIFIED (same) |
| RAG answer faithfulness evaluation | PARTIALLY IMPLEMENTED (heuristic) |
| Coordinates on report form | CODED BUT NOT VERIFIED (API tested) |
| Dashboard filters by date and location | CODED BUT NOT VERIFIED (API tested) |

## 6. Frontend-backend integration audit
- **Every** frontend API call (74) matches a backend route and method; request fields match the backend schemas where the body is a literal (26 checked). Free-form bodies (`json: group`, `json: org`) are checked by hand.
- **Backend routes with no screen:** none (checked by `contract_check.py`). `POST /models` is used by the import form on the Model comparison page; `PATCH /locations/{id}` by the inline editor in Settings.
- **Mock data / placeholders:** none in the app. The landing page's three illustrations contain **example** numbers (a similarity list, a boxed photo, a timeline). They are drawn, labelled "Illustration", and not read from any data. No hard-coded statistics anywhere else.
- **Disconnected buttons:** none found by reading every page; none driven in a browser.
- **Authorization in UI:** pages are role-gated in navigation only; the backend and database enforce everything (tested B1/B2/B3). An admin URL opened by a reporter shows the server's "Administrator role required" error.
- **Org context:** every API path carries the organization id; the backend verifies membership per request (tested); the switcher changes the active org.

## 7. Known limitations still open
- No browser verification of any page (visual design, mobile layout, fonts, accessibility).
- Email notifications; admin "system failure" notifications; invitations by email and account suspension; a live "training" status for models.
- Automatic duplicate analysis at submission needs the optional `SUPABASE_SERVICE_ROLE_KEY` (the one place a privileged key is used; it never answers user data requests).
- Keyword search in RAG re-ranks only the top vector candidates.
- Remaining English: server error messages, health diagnostic notes, the landing illustrations' sample labels.
- Only YOLO and torchvision pipelines are supported. Class merging across datasets is deliberately manual.

## 8. Needs you (D)
1. Create a Supabase project; run migrations 001-005; run your own isolation check (see `docs/SETUP_SUPABASE.md`).
2. Fill `backend/.env` and `frontend/.env.local`.
3. Open every page on a laptop and a phone; send screenshots of anything wrong.
4. Run the Playwright journeys with two accounts.
5. Choose and inspect datasets; train; evaluate; import results (`docs/CV_TRAINING.md`).
6. LLM key; install `requirements-ml.txt` for embeddings; test document upload and answers.
7. Label duplicate pairs and RAG queries; run the evaluations.
8. Native-speaker review of Hindi and Kannada text.
