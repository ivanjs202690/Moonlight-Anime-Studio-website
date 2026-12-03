# Moonlight Anime Studio Forum API

The website forum page is `forum.html`. The Python FastAPI service in `backend/app.py` handles registration, login and discussions. Use a persistent PostgreSQL database in production; SQLite is for local testing only.

## Run locally
```bash
cd backend
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements.txt
uvicorn app:app --reload
```

Set `SECRET_KEY`, `DATABASE_URL`, `ALLOWED_ORIGINS` and `ENVIRONMENT=production` in the API host's environment settings. `ALLOWED_ORIGINS` should contain the exact deployed website origin. Never put secrets in `forum.js`.

Change `API_BASE` in `forum.js` to the deployed API URL. The Java 17+ file under `java/` is a small health-check client. Adobe Flash is discontinued; the browser UI uses HTML5, CSS and JavaScript instead.
