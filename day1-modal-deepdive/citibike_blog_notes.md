# Citibike Heatmap on Modal — Blog Notes

## The Project
- Processed **5 years of NYC Citibike trip data** (2021–2025) — ~27 zip files, ~20GB+ compressed
- Built an **interactive station heatmap** served as a live web endpoint
- Demonstrated three core Modal primitives: `.map()` fan-out, Volumes, and ASGI web endpoints

## Why Fan-Out?
- Each zip file is independent — no shared state between files
- `.map()` spins up **one container per file**, all running in parallel
- 27 containers × ~50-80s of work each = ~1,300s of compute done in ~60s wall-clock
- **Parallelism factor: ~20x+** — the job is bounded by the slowest single container, not the sum
- Without fan-out, this would be a sequential ~20 minute job

## Data Pipeline (`citibike_pipeline.py`)
- **Image:** `debian_slim` + `polars` + `httpx` — minimal, fast to cold start
- **Per-container:** download zip via httpx → unzip in memory → normalize schema → aggregate → write Parquet to Volume
- **Schema normalization:** Citibike changed column names in 2020 (e.g. `starttime` → `started_at`, `start station name` → `start_station_name`) — handled both in a single normalize step
- **Aggregation:** group by `(station_name, lat, lng, direction, week)` → trip count, producing ~1.4M rows total
- **ISO week extraction:** `dt.strftime("%G-W%V")` — enables week-by-week animation and seasonal analysis
- **Combine step:** separate Modal function merges all per-file Parquet parts into `stations_weekly.parquet` and `stations_total.parquet`

## Why Polars?
- Native multi-threaded CSV parsing and groupby — uses all available cores automatically
- Reads directly from `io.BytesIO` (in-memory unzipped bytes) — no disk I/O
- `diagonal_relaxed` concat handles minor schema differences across files gracefully
- Significantly faster than pandas for this aggregation workload at this scale

## Resource Decisions
- **CPU: 8 cores** — polars CSV parsing and groupby are genuinely parallel; meaningful speedup on the compute half of the workload
- **Memory: 16GB** — the 2023 annual zip (1.5GB compressed) expands to ~8-12GB of raw CSV; needed to avoid OOM, not just for speed
- **Key insight:** download (~25s) is network-bound and unaffected by CPU/RAM. The compute half (~50-60s) scales with cores. More resources cut total container time from ~85s → ~50s
- **Over-provisioning is NOT free on Modal** — billed per vCPU-second and per GB-second. Worth it here because the annual containers genuinely use both, and monthly containers are a rounding error in cost
- **Preemption:** Modal runs on spot infrastructure. One container was evicted mid-run — Modal automatically retried with the same input. `.map()` handles this transparently

## Web Endpoint (`citibike_web.py`)
- `@modal.asgi_app()` wrapping FastAPI — all FastAPI code lives inside `serve()` to avoid local import errors
- Reads Parquet from the same Modal Volume on first request, cached in-memory for container lifetime
- **All FastAPI imports must be inside the function** — Modal evaluates module-level code locally before deploying; `fastapi` isn't installed locally

## API Endpoints
- `GET /` — Leaflet.js heatmap UI
- `GET /api/heatmap` — all-time heatmap points, normalized 0–1
- `GET /api/heatmap/weekly?week=2024-W20` — per-week points
- `GET /api/markers` — all stations with name/lat/lng/trips for clickable pins
- `GET /api/top` — #1 station all-time
- `GET /api/top/weekly?week=2024-W20` — #1 station for a specific week
- `GET /api/weeks` — all available ISO week strings

## UI Features
- Dark Leaflet map (CartoDB dark tiles)
- Toggle: all-time heatmap vs. week-by-week slider
- Toggle: departures vs. arrivals
- Week slider with human-readable labels (`"2024-W20"` → `"May 13–19, 2024"`) computed client-side from ISO week math
- Animated playback through all weeks
- Station pins appear at zoom 16+ (clickable, show name + trips)
- **Top station pin** always visible with permanent `★ TOP STATION` label — updates per week in weekly mode
- Checkbox to show/hide all pins (including top station)
- Week total trips displayed when in weekly mode

## Debugging Notes
- `use_earliest` kwarg removed — not supported in the polars version Modal installs
- Monthly file URL format: `YYYYMM-citibike-tripdata.zip` (not `.csv.zip`)
- Departures vs. arrivals look nearly identical — expected, NYC Citibike riders are symmetric across popular stations
- `modal serve` hot-reloads on file save during development; `modal deploy` for a permanent URL

## Deployment
- `modal serve citibike_web.py` — dev mode, requires laptop running
- `modal deploy citibike_web.py` — permanent URL, scales to zero when idle, billed only on requests
