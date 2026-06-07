# Research Web Agent Split

Two-server deployment for Research Web Agent.

- `backend/`: FastAPI API service. It crawls pages, runs extraction, stores jobs, and serves generated CSV downloads.
- `frontend/`: React/Vite web UI. It only sends requests to the backend API and renders job progress/results.

## Architecture

```text
Browser
  -> Frontend server: React static UI
  -> Backend server: FastAPI REST API
       -> Crawl4AI/httpx
       -> rule planner or optional DeepSeek planner
       -> SQLite job store
       -> dynamic CSV exports
```

## Deploy Backend Server

```bash
cd research-web-agent-split
cp backend.deploy.env.example .env
```

Edit `.env`:

```env
DEEPSEEK_API_KEY=your_deepseek_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
BACKEND_PORT=18810
ALLOWED_ORIGINS=http://FRONTEND_SERVER_IP:5173
```

Start:

```bash
docker compose -f docker-compose.backend.yml up -d --build
```

Health check:

```bash
curl http://BACKEND_SERVER_IP:18810/health
```

## Deploy Frontend Server

```bash
cd research-web-agent-split
cp frontend.deploy.env.example .env
```

Edit `.env`:

```env
VITE_API_BASE_URL=http://BACKEND_SERVER_IP:18810
FRONTEND_PORT=5173
```

Start:

```bash
docker compose -f docker-compose.frontend.yml up -d --build
```

Open:

```text
http://FRONTEND_SERVER_IP:5173/
```

## Local Development

Backend:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 18810
```

Frontend:

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

## API Contract

### Create Job

`POST /api/jobs`

Frontend request:

```json
{
  "url": "https://example.com/page",
  "instruction": "按人头爬取，每个人按照网站分类的表爬取7张表",
  "max_pages": 8,
  "max_depth": 1,
  "max_chars_per_chunk": 6000,
  "run_inline": false
}
```

Required fields:

- `url`: target page URL.
- `instruction`: natural-language extraction task.

Optional fields:

- `max_pages`: backend safety limit for followed pages. Default `8`.
- `max_depth`: backend safety limit for link-following depth. Default `1`.
- `max_chars_per_chunk`: reserved chunk size setting. Default `6000`.
- `run_inline`: if `true`, runs synchronously for API smoke tests. UI should use `false`.

Backend response:

```json
{
  "id": "job_id",
  "status": "queued",
  "url": "https://example.com/page",
  "instruction": "task text",
  "created_at": "2026-06-07T00:00:00",
  "updated_at": "2026-06-07T00:00:00",
  "error": null,
  "progress": [
    {
      "step": "created",
      "message": "Job accepted",
      "created_at": "2026-06-07T00:00:00",
      "metadata": {}
    }
  ],
  "exports": [],
  "result": null
}
```

### Read Job

`GET /api/jobs/{job_id}`

Backend response after completion:

```json
{
  "id": "job_id",
  "status": "done",
  "url": "https://example.com/page",
  "instruction": "task text",
  "created_at": "2026-06-07T00:00:00",
  "updated_at": "2026-06-07T00:01:00",
  "error": null,
  "progress": [
    {
      "step": "crawl:entry:done",
      "message": "Entry page fetched",
      "created_at": "2026-06-07T00:00:10",
      "metadata": {
        "url": "https://example.com/page",
        "links": 20
      }
    }
  ],
  "exports": [
    {
      "filename": "entities.csv",
      "label": "Entities",
      "media_type": "text/csv",
      "url": "/api/jobs/job_id/exports/entities.csv"
    }
  ],
  "result": {
    "plan": {
      "objective": "task text",
      "entity_name": "person",
      "output_mode": "entity_tables",
      "follow_link_patterns": ["/people/"],
      "fields": [],
      "table_titles": [],
      "max_tables_per_entity": 7,
      "confidence": 0.75,
      "rationale": "Rule-based bootstrap plan."
    },
    "documents": [
      {
        "url": "https://example.com/page",
        "title": "Page title",
        "markdown": "first 4000 chars only",
        "html": "",
        "links": [],
        "status_code": 200,
        "error": null
      }
    ],
    "entities": [
      {
        "name": "Jane Example",
        "url": "https://example.com/people/jane",
        "tables": [],
        "fields": {}
      }
    ],
    "tables": [],
    "warnings": []
  }
}
```

### Download Export

`GET /api/jobs/{job_id}/exports/{filename}`

Returns the generated CSV or Markdown file. The frontend should prepend `VITE_API_BASE_URL` to the relative `exports[].url`.

## Notes

- The backend controls crawling, extraction, storage, and CSV generation.
- The frontend does not parse websites or run extraction logic.
- Generated files are stored under `backend/data/exports`.
- SQLite job data is stored under `backend/data/jobs.sqlite3`.
