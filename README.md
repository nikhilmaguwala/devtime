# DevTime

Self-hosted WakaTime alternative: coding time + AI token usage, GitHub profile stats.

**Setting up a computer?** Follow [docs/SETUP.md](docs/SETUP.md). No coding needed.

## Architecture

- `backend/` FastAPI + SQLAlchemy + Neon Postgres.
- `web/` (todo) Vite + React dashboard.
- Trackers: **no custom editor plugins needed at first.** Backend speaks the WakaTime
  heartbeat API (`POST /api/v1/users/current/heartbeats[.bulk]`, Basic-auth with API key).
  Users point `~/.wakatime.cfg` at DevTime:

  ```ini
  [settings]
  api_url = https://<your-backend>/api/v1
  api_key = waka_<devtime key>
  ```

  Every existing WakaTime editor plugin and the Chrome extension then work unchanged.
- AI usage: `POST /api/v1/ai-usage` (provider, model, tokens). Feed from Claude Code
  transcripts / hooks via a small CLI (todo).
- GitHub profile: scheduled GitHub Action calls public stats endpoint, renders README
  section (todo).

## Roadmap

1. [x] Backend core: auth, API keys, heartbeats, summary, AI usage
2. [ ] WakaTime import: data dump (`POST /users/current/data_dumps`) for full history,
       resumable job (`import_jobs`), per-day heartbeat fetch as fallback
3. [ ] Dashboard (login, key page, charts, import progress)
4. [ ] AI usage collector CLI
5. [ ] GitHub profile action + public stats endpoint
6. [ ] Alembic migrations, rate limits, deploy

## Run

```bash
cd backend
py -m venv .venv && .venv/Scripts/pip install -r requirements.txt
cp .env.example .env   # fill DATABASE_URL
.venv/Scripts/uvicorn app.main:app --reload
```

## Deploy steps

1. Push repo to GitHub (`.env` files are gitignored).
2. Render: New > Blueprint > pick repo (reads `render.yaml`). Set `DATABASE_URL` (Neon pooled URL)
   and `CORS_ORIGINS` (your Vercel URL, set after step 3). `JWT_SECRET` is generated.
   Note the API URL, e.g. `https://devtime-api.onrender.com`.
3. Vercel: Import repo, Root Directory `web`, env `VITE_API_URL` = Render URL. Deploy.
4. Back on Render, set `CORS_ORIGINS` to the Vercel URL and redeploy.
5. Register on the dashboard, create an API key, put `api_url = <render>/api/v1` in `~/.wakatime.cfg`.
6. GitHub profile: copy `github-action/example-workflow.yml` to your profile repo.

## Deploy (free)

- Dashboard: Vercel.
- API: Render free web service (sleeps after 15 min idle, ~30s cold start; trackers
  queue heartbeats offline so this is OK) or Koyeb/Fly. Vercel serverless works for
  the API but cannot run the long import job.
