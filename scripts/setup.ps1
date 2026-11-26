# Windows PowerShell: first-time setup. Run from the project root.
Set-StrictMode -Version Latest
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt pyyaml
Copy-Item backend\.env.example backend\.env -ErrorAction SilentlyContinue
Copy-Item frontend\.env.example frontend\.env.local -ErrorAction SilentlyContinue
Push-Location frontend; npm install; Pop-Location
Write-Host "Now edit backend\.env and frontend\.env.local with your Supabase values (see docs\SETUP_SUPABASE.md)."
