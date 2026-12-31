# Backend API — Next-Gen Online Food Delivery Platform

Modular Flask REST API built with the Application Factory pattern, Flask Blueprints, Marshmallow validation, Flask-CORS, Flask-JWT-Extended (prepared for Phase 5), and Boto3 (prepared for Phase 6+).

> **Phase 4 Note:** Persistence currently uses a temporary in-memory development repository (`app/models/dev_store.py`). Data resets when the Flask process restarts. DynamoDB persistence will be wired in Phase 6.

## Quick Start (Windows PowerShell)

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python run.py
```

Run tests:
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
