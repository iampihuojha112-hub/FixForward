# Troubleshooting
- **401 "Invalid or expired token" but login works**: the backend checks tokens with `SUPABASE_JWT_SECRET` (HS256). If your project uses
  newer asymmetric signing keys, tokens will not verify. Use the legacy JWT secret option in Supabase settings, or extend `backend/app/core/auth.py` to use the project's JWKS.
- **503 "Authentication is not configured"**: `SUPABASE_JWT_SECRET` is empty.
- **403 "Not a member"**: you are logged into a different organization. Clear `localStorage.ff_org` or re-join.
- **Photos do not upload**: path must start with the organization id; buckets come from `002_rls.sql`.
- **Assistant: "AI provider is not configured"**: set `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL` in `backend/.env`.
- **Assistant: embedding unavailable**: `pip install -r backend/requirements-ml.txt`.
- **Document stays `pending` or `failed`**: read the error under its name on the Knowledge page.
- **Map is empty**: reports need latitude and longitude (the report form does not collect coordinates yet; add them via locations).
- **Hindi/Kannada text looks broken**: you are offline, so Google Fonts did not load. Fallback system fonts may lack glyphs.

- **"Computer Vision model is not configured or loaded."** is expected until you train a model and set `CV_MODEL_PATH`. For a `.pth` model, `model.json` must be in the same folder.
- **Reporter sees "No analysis results"**: analysis runs after submit only when a model is configured. An administrator can press "Analyse photo" later.
- **No duplicate suggestions right after submitting**: without `SUPABASE_SERVICE_ROLE_KEY` they are computed when an administrator opens the report.
- **Password reset page says "Open this page from the link"**: open it from the email link; add `/reset-password` to Supabase's allowed redirect URLs.
- **Document stays "Pending"**: embeddings need `pip install -r backend/requirements-ml.txt`; read the error shown under the document.
- **"an organization must keep at least one administrator"**: promote someone else before demoting or removing the last administrator.
- **Photo does not show on a report**: Storage rules allow only the report's reporter or an organization administrator, and the file path must be `<org-id>/<report-id>/<file>`.
