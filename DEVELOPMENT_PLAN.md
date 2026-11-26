# FixForward Development Plan (Phase 0)

Status words: Implemented / Tested successfully / Externally verified /
Not tested / Requires user action / Not implemented.

## 1. Understanding
Multi-organization, multilingual (EN/HI/KN) infrastructure maintenance platform.
Two roles only: Reporter, Administrator. Not campus-specific. No 3D. Signature
feature: Recurring Infrastructure Risk Detection.

## 2. Architecture (modular monolith, no microservices)
- frontend/  Next.js + TypeScript + Tailwind + next-intl (i18n) + MapLibre (2D map) + Recharts
- backend/   FastAPI layers: api -> services -> domain -> repositories -> infrastructure
- database/  Supabase Postgres: ordered migrations, RLS on every tenant table, pgvector, seeds
- ml/        computer_vision, duplicate_detection, rag (training/eval scripts, no data inside repo)
- Tenant isolation: organization_id on every table + RLS + backend membership checks
  + org-scoped storage paths + org filter inside vector search.
- AI features degrade gracefully (CV model missing -> "Computer Vision model is not
  configured or loaded."; no LLM key -> assistant disabled message).

## 3. Datasets
I have NO access to your local datasets. Nothing about CUBIT, MBDD2025, NYC311 or
Quora is verified. Dataset paths will come from a config file. Scripts run on your
Windows PC or Colab; you send me small outputs; I adapt. Licences: unverified.

## 4. What I can build without any dataset
Everything except real model training: frontend, backend, DB/RLS, workflows, risk
detection, RAG, LLM, analytics, health page, CV code (parsers, splits, training and
eval scripts, inference API).

## 5. Needs you
Supabase project + keys, LLM/embedding API key, Python/Node install, dataset paths,
running training (PowerShell or Colab), sharing metrics, copying model files.

## 6. Environment limits (to be checked, not assumed)
Can't claim Supabase, GPU, browser tests or training worked unless actually run.

## 7. Order
P1 design + frontend shell -> P2 backend -> P3 DB/RLS -> P4 core workflow ->
P5 CV pipeline -> P6 duplicates + priority -> P7 recurring risk -> P8 RAG ->
P9 GenAI -> P10 analytics/health -> P11 QA -> P12 handoff.
Risks: Kannada font rendering, RLS mistakes, RAG prompt injection, CV class mismatch.
