# RepoMind
A full-stack MSc research prototype for software repository understanding and risk analysis.

## Features
- React + TypeScript dashboard.
- FastAPI backend with ZIP upload and safe extraction limits.
- Python AST analysis: lines of code, functions, classes, imports and complexity proxy.
- Static checks for `eval`/`exec`, bare `except`, empty exception handlers and possible hard-coded secrets.
- Approximate Python import dependency graph.
- Explainable Low / Medium / High risk scoring.
- SQLite persistence and JSON report download.

**Important:** The current risk engine is a transparent heuristic, not a trained ML model. Scores are estimates for prioritization, not proof of bugs. No validated ML model or labeled dataset is bundled.

## Requirements
Python 3.12 recommended; Node.js 20+.

## Backend — Windows PowerShell
```powershell
cd RepoMind\backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```
API: http://127.0.0.1:8000 — Swagger: http://127.0.0.1:8000/docs

If activation is blocked:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Frontend — open a second terminal
```powershell
cd RepoMind\frontend
npm install
npm run dev
```
Open http://localhost:5173.

## Test
Upload `datasets/sample-repository.zip` from this project. It contains intentionally risky sample patterns for demonstration only.

## Limitations
Detailed AST analysis currently supports Python. Other file types are counted, not deeply parsed. Dependency resolution is approximate. This is a local research prototype; do not expose it publicly without additional security controls.
