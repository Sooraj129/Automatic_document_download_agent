# Download Property Agent

Headless multi-county property document scraper, file-system-tracked dashboard,
admin login, and chatbot — all wired into a single workflow.

## Layout

```
DownloadPropertyAgent/
  backend/    Node.js + TypeScript API (Express, chokidar, node-cron, JWT)
  frontend/   React + Vite admin dashboard
  scraper/    Python Playwright scrapers (one file per county)
  downloads/  Source-of-truth file store: <County>/<YYYY-MM-DD>/file.pdf
  logs/       Per-county execution logs
```

## Storage rule

The file system is the only source of truth. Every dashboard number is
derived from scanning `downloads/<County>/<YYYY-MM-DD>/`. There is no DB
table tracking documents.

## Quick start

```bash
# 1. Backend
cd backend
npm install
npm run dev          # http://localhost:5000

# 2. Frontend (separate terminal)
cd frontend
npm install
npm run dev          # http://localhost:3000  (admin / admin)

# 3. Python scrapers (separate terminal)
cd scraper
pip install -r requirements.txt
python -m playwright install chromium
```

The backend auto-loads `backend/src/config/counties.json`, schedules every
enabled county via `node-cron`, and watches `downloads/` with `chokidar`.

## Useful endpoints

| Method | Path                  | Notes                              |
|--------|-----------------------|------------------------------------|
| POST   | `/api/auth/login`     | `{ username, password }` → token   |
| GET    | `/api/dashboard/stats`| folder-derived totals + jobs       |
| GET    | `/api/dashboard/recent`| latest files (limit query param)  |
| GET    | `/api/county/list`    | counties + per-county job + stats  |
| POST   | `/api/county/add`     | `{ name, scraper, schedule, enabled }` |
| POST   | `/api/county/start`   | start cron schedule                |
| POST   | `/api/county/stop`    | stop schedule + kill process       |
| POST   | `/api/county/run`     | run scraper once now               |
| POST   | `/api/county/report`  | scraper → backend run summary      |
| POST   | `/api/chat/query`     | chatbot Q&A over file stats        |

All routes except `/auth/login` and `/county/report` require
`Authorization: Bearer <token>`.
