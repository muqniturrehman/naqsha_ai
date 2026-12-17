# Deployment

Two paths: Docker-Compose on a small cloud VM, or a Hugging Face Space.
Both ship the same bytes.

## Local one-shot (Windows)

```powershell
# Create venv + install, then launch backend (uvicorn) and frontend
# (Vite) in two new PowerShell windows.
.\scripts\dev.ps1

# Demo-mode (serves cached plans for the 5 demo briefs if the LLM is
# unreachable):
.\scripts\dev.ps1 -DemoMode
```

Open <http://localhost:5173>. Close the two spawned windows to stop.

## Docker Compose (any OS with Docker)

```bash
# From the repo root.
docker compose up --build
# ...
# Open http://localhost:8080
```

Behaviour:

- Backend exposes port **8000** on the host (so you can hit `/health`
  and `/openapi.json` directly during debugging).
- Frontend is served by nginx on port **8080** and proxies `/api/*`
  back to the backend over the compose network.
- `NAQSHA_DEMO_MODE=1` is set by default so the five demo briefs resolve
  from cached JSON on the backend image. Remove it in
  `docker-compose.yml` to force the live LLM path.

### Backend environment

| Var | Default | What it does |
| --- | --- | --- |
| `OPENAI_API_KEY` | _(empty)_ | If set and not `changeme`, the real OpenAI-compatible client is used; otherwise the MockLLM with the library responder. |
| `OPENAI_BASE_URL` | `https://api.groq.com/openai/v1` | Any OpenAI-compatible host. |
| `OPENAI_MODEL` | `llama-3.3-70b-versatile` | Any model the base URL supports. |
| `NAQSHA_DEMO_MODE` | `0` | When `1`, the five cached briefs resolve without an LLM call. |
| `NAQSHA_CORS_ORIGINS` | _(empty)_ | Comma-separated extra allowed origins. `*` opens it to everyone (demo-only). |
| `NAQSHA_DB_URL` | `sqlite:///naqsha.db` | SQLAlchemy URL. For Postgres: `postgresql+psycopg://...` |
| `NAQSHA_MARLA_SQ_FT` | `225` | Marla size in sq ft. Lahore usually 225; some societies 272.25. |

## Hugging Face Spaces (free tier)

The simplest layout is **two Spaces**: one `docker` Space for the
backend, one for the frontend. Both point at the same repo.

### Backend space

1. Create a new Space, SDK = Docker.
2. Add the backend secret `OPENAI_API_KEY` (optional — the library
   responder is the fallback).
3. Set `NAQSHA_DEMO_MODE=1` in the Space's environment variables so
   the demo stays up even when the key hits quota.
4. The Dockerfile at `backend/Dockerfile` already honours `$PORT`,
   which HF Spaces sets for you (typically 7860). No code changes.
5. Space URL becomes e.g. `https://<user>-naqsha-backend.hf.space`.

### Frontend space

1. Another Docker Space.
2. Set `BACKEND_URL=https://<user>-naqsha-backend.hf.space` in its
   environment so nginx proxies `/api/*` to the backend Space.
3. On the backend Space, add the frontend's URL to
   `NAQSHA_CORS_ORIGINS` (comma-separated). For a public demo, you
   can set `NAQSHA_CORS_ORIGINS=*` on the backend Space — our CORS
   middleware then drops `allow_credentials` to stay browser-safe.
4. Visit the frontend Space URL and you have the whole app.

### Persistent SQLite

By default `NAQSHA_DB_URL=sqlite:////data/naqsha.db` on the backend
image and `/data` is a VOLUME; HF Spaces handles persistence
automatically. For a cloud VM, mount the host path onto `/data` so
projects survive container restarts.

## Checklist before the demo

- `pytest` green (232+ tests).
- `npm run build` green on the frontend.
- `GET /health` returns `{"status":"ok", ...}`.
- Browsing `http://<frontend>/` loads the editor; brief flow kicks off a
  plan generation; 2D editor shows the plan; 3D view loads inside 2 s;
  Export PDF downloads a 3-page PDF.
