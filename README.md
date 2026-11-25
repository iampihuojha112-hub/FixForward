# FixForward

A multi-organization, three-language (English, Hindi, Kannada) platform for reporting and managing infrastructure problems.
It combines computer vision, duplicate detection, recurring-risk detection and a document-based AI assistant.
Two roles only: **Reporter** and **Administrator**.

**Read `docs/IMPLEMENTATION_STATUS.md` first.** It is an evidence-based audit: what is built, what was tested (and against what), what has never been verified, and what you still have to do. Nothing has been verified against a real Supabase project, a browser, a GPU or an AI provider yet.

## What is in the box
| Folder | What |
|---|---|
| `frontend/` | Next.js + TypeScript + Tailwind app (landing page, auth, reporter and admin pages) |
| `backend/` | FastAPI API (auth checks, reports, risk alerts, analytics, documents, assistant, health) |
| `database/` | Supabase migrations (tables, row-level security, triggers, search function) and an RLS test |
| `ml/` | Scripts for computer-vision training/evaluation, duplicate-detection evaluation, RAG evaluation |
| `design-system/` | Design rules made with the ui-ux-pro-max skill, plus our overrides |
| `docs/` | Guides |

## Quick start (Windows PowerShell)
1. `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1`
2. Create a Supabase project and run the 6 migrations in order (`docs/SETUP_SUPABASE.md`).
3. Fill `backend\.env` and `frontend\.env.local`.
4. Backend: `cd backend; uvicorn app.main:app --reload`  (API docs at http://localhost:8000/docs)
5. Frontend: `cd frontend; npm run dev`  (http://localhost:3000)

## Run the tests
See `docs/TESTING.md` (unit tests, contract checks, database tests on PostgreSQL, live-stack tests with PostgREST, Playwright journeys).
Quick: `cd backend; python -m pytest -q --ignore=tests/integration`, `python -m pytest ml\tests -q`, `cd frontend; npx tsc --noEmit; npx vitest run`.

## Training the image-defect model
See `docs/CV_TRAINING.md` (YOLO and Faster R-CNN/SSD). No model is included and none has been trained. Until you train one and set `CV_MODEL_PATH`, the app shows
"Computer Vision model is not configured or loaded." and never fakes a detection.
