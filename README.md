# Tempest Weather Station Manager

A simple dashboard to manage your Tempest Weather Station data: store API token, set poll interval, add observed stations, pull historic observations, and download data as Excel.

## Requirements

- Python 3.11+
- Tempest API token (Personal Access Token from [Tempest Web App](https://tempestwx.com) → Settings → Data Authorizations → Create Token)

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate   # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8080
```

Open [http://localhost:8080](http://localhost:8080) for the dashboard.

Data is stored in `data/app.db` (created automatically). Set `DATA_DIR` or `SQLITE_PATH` to change location.

## Run on Synology (Container Manager)

1. Build the image (on your machine or Synology if it has Docker):
   ```bash
   docker build -t tempest-weather-app .
   ```
   For ARM-based Synology (e.g. DS220+), build for your platform:
   ```bash
   docker buildx build --platform linux/arm64 -t tempest-weather-app .
   ```

2. In Synology Container Manager (Docker):
   - Create a new container from image `tempest-weather-app`
   - Map container port **8080** to a host port (e.g. 8080)
   - Add a **volume**: host folder (e.g. `docker/tempest-app/data`) → container path `/data`
   - Set environment variable: `DATA_DIR=/data`
   - Set restart policy to **Restart unless stopped**
   - Start the container

3. Open the dashboard at `http://<synology-ip>:8080`

## Features

- **Settings:** Save your Tempest API token and poll interval (minutes).
- **Observed stations:** Add/remove station IDs; at least one required. Use "Load my stations" to pick from your Tempest account.
- **Live polling:** Background job fetches the latest observation per station every N minutes and stores it (duplicates are skipped).
- **Pull historic data:** Choose a date range and periodicity (1, 15, or 60 minutes); observations are fetched in 5-day chunks. Duplicates are never stored; the UI shows how many were inserted and how many were skipped.
- **Download:** Export all stored observations as an Excel (.xlsx) file.

## API

- `GET /api/settings` — token set?, poll_interval_minutes
- `PUT /api/settings/token` — body: `{ "token": "…" }`
- `PUT /api/settings/poll_interval` — body: `{ "poll_interval_minutes": 15 }`
- `GET /api/stations/observed` — list observed station IDs
- `POST /api/stations/observed` — body: `{ "station_id": 123 }`
- `DELETE /api/stations/observed/{id}` — remove station (at least one must remain)
- `GET /api/stations/mine` — list your Tempest stations (for dropdown)
- `GET /api/observations` — list stored observations
- `GET /api/observations/excel` — download .xlsx (optional query: `station_ids`, `date_from`, `date_to` as YYYY-MM-DD)
- `POST /api/observations/backfill` — body: `{ "time_start": "…", "time_end": "…", "periodicity_minutes": 15 }`

## Testing

**Local (venv):**
```bash
pip install -r requirements.txt
python -m pytest tests/ -v
```

**Docker:** Rebuild the image (so `tests/` and pytest are included), then run:
```bash
docker compose build
docker compose run --rm app python -m pytest tests/ -v
```
Use `python -m pytest` so pytest is found via the interpreter (no `pytest` in PATH).

Tests use a temporary database and do not require a real Tempest token.
