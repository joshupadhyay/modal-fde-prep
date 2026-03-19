"""
Citibike Heatmap — Modal Web Endpoint

Serves an interactive Leaflet heatmap of Citibike trip data.
Reads Parquet files written by citibike_pipeline.py from a Modal Volume.

Serve:
  modal serve citibike_web.py

Deploy (persistent URL):
  modal deploy citibike_web.py

Endpoints:
  GET /                         — interactive heatmap UI
  GET /api/heatmap              — all-time heatmap points
  GET /api/heatmap/weekly       — per-week heatmap (?week=2024-W01&direction=start)
  GET /api/stations             — top 20 stations by starts / ends
  GET /api/weeks                — list of all available week strings
  GET /api/top                  — #1 start station and #1 end station all-time
"""

import modal

app = modal.App("citibike-web")

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("polars", "fastapi", "uvicorn")
)

volume = modal.Volume.from_name("citibike-results", create_if_missing=True)
MOUNT_PATH = "/mnt/data"


@app.function(image=image, volumes={MOUNT_PATH: volume})
@modal.asgi_app()
def serve():
    from fastapi import FastAPI, Query
    from fastapi.responses import HTMLResponse, JSONResponse
    import polars as pl
    from pathlib import Path

    web_app = FastAPI(title="Citibike Heatmap")

    # Container-lifetime cache
    _cache: dict = {}

    def _load():
        if _cache:
            return
        totals_path = Path(f"{MOUNT_PATH}/stations_total.parquet")
        weekly_path = Path(f"{MOUNT_PATH}/stations_weekly.parquet")
        if totals_path.exists():
            _cache["totals"] = pl.read_parquet(totals_path)
        if weekly_path.exists():
            _cache["weekly"] = pl.read_parquet(weekly_path)
            _cache["weeks"] = _cache["weekly"]["week"].unique().sort().to_list()

    def _not_ready():
        return JSONResponse(
            {"error": "Data not yet available. Run: modal run citibike_pipeline.py"},
            status_code=503,
        )

    @web_app.get("/", response_class=HTMLResponse)
    async def index():
        return HTMLResponse(_HTML)

    @web_app.get("/api/heatmap")
    async def get_heatmap(direction: str = Query("start")):
        _load()
        if "totals" not in _cache:
            return _not_ready()
        df = _cache["totals"].filter(pl.col("direction") == direction).drop_nulls(["lat", "lng"])
        max_trips = df["trips"].max() or 1
        points = (
            df.select([
                pl.col("lat").round(5),
                pl.col("lng").round(5),
                (pl.col("trips") / max_trips).round(4).alias("intensity"),
            ])
            .rows()
        )
        return {"direction": direction, "max_trips": int(max_trips), "points": points}

    @web_app.get("/api/heatmap/weekly")
    async def get_weekly_heatmap(
        week: str = Query(...),
        direction: str = Query("start"),
    ):
        _load()
        if "weekly" not in _cache:
            return _not_ready()
        df = (
            _cache["weekly"]
            .filter((pl.col("week") == week) & (pl.col("direction") == direction))
            .drop_nulls(["lat", "lng"])
        )
        if len(df) == 0:
            return {"week": week, "direction": direction, "max_trips": 0, "points": []}
        max_trips = df["trips"].max() or 1
        points = (
            df.select([
                pl.col("lat").round(5),
                pl.col("lng").round(5),
                (pl.col("trips") / max_trips).round(4).alias("intensity"),
            ])
            .rows()
        )
        return {
            "week": week,
            "direction": direction,
            "max_trips": int(max_trips),
            "total_trips": int(df["trips"].sum()),
            "points": points,
        }

    @web_app.get("/api/stations")
    async def get_stations():
        _load()
        if "totals" not in _cache:
            return _not_ready()
        totals = _cache["totals"]
        return {
            "total_stations": totals["station_name"].n_unique(),
            "top_starts": totals.filter(pl.col("direction") == "start").sort("trips", descending=True).head(20).to_dicts(),
            "top_ends": totals.filter(pl.col("direction") == "end").sort("trips", descending=True).head(20).to_dicts(),
        }

    @web_app.get("/api/weeks")
    async def get_weeks():
        _load()
        return {"weeks": _cache.get("weeks", [])}

    @web_app.get("/api/top")
    async def get_top():
        _load()
        if "totals" not in _cache:
            return _not_ready()
        totals = _cache["totals"]
        top_start = totals.filter(pl.col("direction") == "start").sort("trips", descending=True).head(1).to_dicts()
        top_end = totals.filter(pl.col("direction") == "end").sort("trips", descending=True).head(1).to_dicts()
        return {
            "top_start": top_start[0] if top_start else None,
            "top_end": top_end[0] if top_end else None,
        }

    @web_app.get("/api/top/weekly")
    async def get_top_weekly(week: str = Query(...), direction: str = Query("start")):
        """Busiest station for a specific week."""
        _load()
        if "weekly" not in _cache:
            return _not_ready()
        df = (
            _cache["weekly"]
            .filter((pl.col("week") == week) & (pl.col("direction") == direction))
            .sort("trips", descending=True)
            .head(1)
        )
        return {"station": df.to_dicts()[0] if len(df) > 0 else None}

    @web_app.get("/api/markers")
    async def get_markers(direction: str = Query("start")):
        """All stations with name, lat, lng, trips — for clickable map markers."""
        _load()
        if "totals" not in _cache:
            return _not_ready()
        df = (
            _cache["totals"]
            .filter(pl.col("direction") == direction)
            .drop_nulls(["lat", "lng", "station_name"])
            .sort("trips", descending=True)
        )
        return {
            "direction": direction,
            "stations": df.select(["station_name", "lat", "lng", "trips"]).to_dicts(),
        }

    return web_app


# ---------------------------------------------------------------------------
# HTML — Leaflet + leaflet-heat interactive heatmap
# ---------------------------------------------------------------------------
_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Citibike Station Heatmap</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script src="https://leaflet.github.io/Leaflet.heat/dist/leaflet-heat.js"></script>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #0f1117; color: #e8eaf0; }
    #map { width: 100vw; height: 100vh; }

    #panel {
      position: absolute; top: 16px; left: 16px; z-index: 1000;
      background: rgba(15, 17, 23, 0.92);
      border: 1px solid rgba(255,255,255,0.1);
      border-radius: 12px;
      padding: 16px 20px;
      min-width: 300px;
      backdrop-filter: blur(8px);
      box-shadow: 0 4px 24px rgba(0,0,0,0.5);
    }

    h1 { font-size: 15px; font-weight: 600; letter-spacing: 0.02em; margin-bottom: 14px; color: #fff; }

    .row { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }
    label { font-size: 12px; color: #9ca3af; min-width: 70px; }

    select, input[type=range] { flex: 1; }
    select {
      background: #1e2130; border: 1px solid rgba(255,255,255,0.15);
      color: #e8eaf0; border-radius: 6px; padding: 4px 8px; font-size: 13px;
    }

    input[type=range] { accent-color: #4f9cf9; }

    #week-label {
      font-size: 13px; font-weight: 600; color: #4f9cf9;
      min-width: 80px; text-align: right;
    }

    .toggle-group { display: flex; gap: 6px; flex: 1; }
    .toggle-btn {
      flex: 1; padding: 4px 0; border-radius: 6px; border: 1px solid rgba(255,255,255,0.15);
      background: #1e2130; color: #9ca3af; font-size: 12px; cursor: pointer; transition: all 0.15s;
    }
    .toggle-btn.active { background: #4f9cf9; color: #fff; border-color: #4f9cf9; }

    #status {
      font-size: 11px; color: #6b7280; margin-top: 12px; padding-top: 10px;
      border-top: 1px solid rgba(255,255,255,0.07);
    }
    #status span { color: #9ca3af; }

    #top-station { font-size: 11px; color: #6b7280; margin-top: 6px; }
    #top-station span { color: #e8eaf0; }

    .animate-btn {
      width: 100%; margin-top: 8px; padding: 6px;
      background: #1e2130; border: 1px solid rgba(255,255,255,0.15);
      color: #9ca3af; border-radius: 6px; cursor: pointer; font-size: 12px;
      transition: all 0.15s;
    }
    .animate-btn:hover { background: #2a2f45; color: #e8eaf0; }
    .animate-btn.playing { color: #4f9cf9; border-color: #4f9cf9; }

    .top-label {
      background: #4f9cf9; color: #fff; border: none; border-radius: 4px;
      font-size: 10px; font-weight: 700; padding: 2px 6px;
      box-shadow: 0 1px 4px rgba(0,0,0,0.4);
      white-space: nowrap;
    }
    .top-label::before { display: none; }
  </style>
</head>
<body>

<div id="map"></div>

<div id="panel">
  <h1>Citibike Station Heatmap</h1>

  <div class="row">
    <label>View</label>
    <div class="toggle-group">
      <button class="toggle-btn active" data-mode="alltime" onclick="setMode('alltime',this)">All-time</button>
      <button class="toggle-btn" data-mode="weekly" onclick="setMode('weekly',this)">By week</button>
    </div>
  </div>

  <div class="row">
    <label>Direction</label>
    <div class="toggle-group">
      <button class="toggle-btn active" data-dir="start" onclick="setDirection('start',this)">Departures</button>
      <button class="toggle-btn" data-dir="end" onclick="setDirection('end',this)">Arrivals</button>
    </div>
  </div>

  <div class="row" id="week-row" style="display:none">
    <label>Week</label>
    <input type="range" id="week-slider" min="0" max="0" value="0" oninput="onSlider(this.value)" />
    <span id="week-label">—</span>
  </div>

  <button class="animate-btn" id="anim-btn" style="display:none" onclick="toggleAnimate()">▶ Play animation</button>

  <div class="row" style="margin-top:8px">
    <label style="min-width:unset;display:flex;align-items:center;gap:6px;cursor:pointer">
      <input type="checkbox" id="pins-checkbox" checked onchange="togglePins(this)" style="accent-color:#4f9cf9;width:14px;height:14px;cursor:pointer" />
      Citibike Station Pins
    </label>
  </div>

  <div id="status">Stations: <span id="stat-stations">—</span> &nbsp;·&nbsp; Points: <span id="stat-points">—</span></div>
  <div id="week-trips" style="font-size:11px;color:#6b7280;margin-top:4px;display:none">Week total: <span id="stat-week-trips">—</span> trips</div>
  <div id="top-station">Top station: <span id="stat-top">—</span></div>
</div>

<script>
  const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];

  function isoWeekToRange(weekStr) {
    const [yearStr, weekPart] = weekStr.split('-W');
    const year = parseInt(yearStr), week = parseInt(weekPart);
    // Jan 4 is always in ISO week 1; find its Monday
    const jan4 = new Date(year, 0, 4);
    const jan4Day = jan4.getDay() || 7;
    const mon = new Date(jan4);
    mon.setDate(jan4.getDate() - (jan4Day - 1) + (week - 1) * 7);
    const sun = new Date(mon);
    sun.setDate(mon.getDate() + 6);
    if (mon.getMonth() === sun.getMonth()) {
      return `${MONTHS[mon.getMonth()]} ${mon.getDate()}–${sun.getDate()}, ${sun.getFullYear()}`;
    }
    return `${MONTHS[mon.getMonth()]} ${mon.getDate()} – ${MONTHS[sun.getMonth()]} ${sun.getDate()}, ${sun.getFullYear()}`;
  }

  const map = L.map('map', { zoomControl: false }).setView([40.730, -73.985], 12);
  L.control.zoom({ position: 'bottomright' }).addTo(map);

  L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
    attribution: '© OpenStreetMap contributors © CARTO',
    maxZoom: 19,
  }).addTo(map);

  let heatLayer = null;
  let markerLayer = L.layerGroup().addTo(map);
  let topMarkerLayer = L.layerGroup().addTo(map);
  let markerData = {};  // cache: direction -> stations array
  let pinsVisible = true;
  let weeks = [];
  let currentMode = 'alltime';
  let currentDirection = 'start';
  let animTimer = null;
  let currentWeekIdx = 0;
  const MARKER_ZOOM = 16;

  function setHeat(points) {
    if (heatLayer) map.removeLayer(heatLayer);
    heatLayer = L.heatLayer(points, {
      radius: 18, blur: 22, maxZoom: 14,
      gradient: { 0.2: '#1a73e8', 0.5: '#34a853', 0.75: '#fbbc04', 1.0: '#ea4335' },
    }).addTo(map);
    document.getElementById('stat-points').textContent = points.length.toLocaleString();
  }

  async function loadAlltime() {
    const res = await fetch(`/api/heatmap?direction=${currentDirection}`);
    const data = await res.json();
    setHeat(data.points || []);
    document.getElementById('stat-stations').textContent = (data.points || []).length.toLocaleString();
  }

  async function loadWeek(week) {
    document.getElementById('week-label').textContent = isoWeekToRange(week);
    const res = await fetch(`/api/heatmap/weekly?week=${encodeURIComponent(week)}&direction=${currentDirection}`);
    const data = await res.json();
    setHeat(data.points || []);
    document.getElementById('stat-stations').textContent = (data.points || []).length.toLocaleString();
    document.getElementById('week-trips').style.display = 'block';
    document.getElementById('stat-week-trips').textContent = (data.total_trips || 0).toLocaleString();
    loadTop(week);
  }

  async function loadWeeks() {
    const res = await fetch('/api/weeks');
    const data = await res.json();
    weeks = data.weeks || [];
    const slider = document.getElementById('week-slider');
    slider.max = weeks.length - 1;
    slider.value = 0;
    if (weeks.length > 0) document.getElementById('week-label').textContent = isoWeekToRange(weeks[0]);
  }

  async function loadMarkers(direction) {
    if (!markerData[direction]) {
      const res = await fetch(`/api/markers?direction=${direction}`);
      const data = await res.json();
      markerData[direction] = data.stations || [];
    }
    renderMarkers(direction);
  }

  function renderMarkers(direction) {
    markerLayer.clearLayers();
    if (!pinsVisible || map.getZoom() < MARKER_ZOOM) return;
    const stations = markerData[direction] || [];
    stations.forEach(s => {
      const marker = L.circleMarker([s.lat, s.lng], {
        radius: 5,
        fillColor: '#4f9cf9',
        color: '#fff',
        weight: 1.5,
        fillOpacity: 0.5,
      });
      marker.bindPopup(`
        <div style="font-family:-apple-system,sans-serif;min-width:180px">
          <div style="font-weight:600;margin-bottom:4px">${s.station_name}</div>
          <div style="color:#666;font-size:12px">${direction === 'start' ? 'Departures' : 'Arrivals'}: <strong>${s.trips.toLocaleString()}</strong></div>
          <div style="color:#999;font-size:11px;margin-top:2px">${s.lat.toFixed(5)}, ${s.lng.toFixed(5)}</div>
        </div>
      `);
      marker.addTo(markerLayer);
    });
  }

  map.on('zoomend', () => {
    if (pinsVisible && map.getZoom() >= MARKER_ZOOM) loadMarkers(currentDirection);
    else markerLayer.clearLayers();
  });

  function togglePins(checkbox) {
    pinsVisible = checkbox.checked;
    if (pinsVisible) {
      if (map.getZoom() >= MARKER_ZOOM) loadMarkers(currentDirection);
      topMarkerLayer.addTo(map);
    } else {
      markerLayer.clearLayers();
      topMarkerLayer.remove();
    }
  }

  async function loadTop(week = null) {
    let s;
    if (week) {
      const res = await fetch(`/api/top/weekly?week=${encodeURIComponent(week)}&direction=${currentDirection}`);
      const data = await res.json();
      s = data.station;
    } else {
      const res = await fetch('/api/top');
      const data = await res.json();
      s = currentDirection === 'start' ? data.top_start : data.top_end;
    }
    if (s) {
      document.getElementById('stat-top').textContent =
        `${s.station_name} (${s.trips.toLocaleString()} trips)`;
      map.closePopup();
      topMarkerLayer.clearLayers();
      const marker = L.circleMarker([s.lat, s.lng], {
        radius: 8,
        fillColor: '#4f9cf9',
        color: '#fff',
        weight: 2,
        fillOpacity: 0.95,
      });
      marker.bindTooltip('★ TOP STATION', { permanent: true, direction: 'top', className: 'top-label' });
      marker.bindPopup(`
        <div style="font-family:-apple-system,sans-serif;min-width:180px">
          <div style="font-size:11px;font-weight:600;color:#4f9cf9;margin-bottom:4px">★ TOP STATION</div>
          <div style="font-weight:600;margin-bottom:4px">${s.station_name}</div>
          <div style="color:#666;font-size:12px">${currentDirection === 'start' ? 'Departures' : 'Arrivals'}: <strong>${s.trips.toLocaleString()}</strong></div>
        </div>
      `);
      marker.addTo(topMarkerLayer);
    }
  }

  function setMode(mode, btn) {
    currentMode = mode;
    document.querySelectorAll('[data-mode]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    const weekRow = document.getElementById('week-row');
    const animBtn = document.getElementById('anim-btn');
    if (mode === 'weekly') {
      weekRow.style.display = 'flex';
      animBtn.style.display = 'block';
      if (weeks.length === 0) loadWeeks().then(() => { if (weeks[0]) loadWeek(weeks[0]); });
      else loadWeek(weeks[currentWeekIdx]);
    } else {
      weekRow.style.display = 'none';
      animBtn.style.display = 'none';
      document.getElementById('week-trips').style.display = 'none';
      stopAnimate();
      loadAlltime();
    }
  }

  function setDirection(dir, btn) {
    currentDirection = dir;
    document.querySelectorAll('[data-dir]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    if (currentMode === 'alltime') { loadAlltime(); loadTop(); }
    else loadWeek(weeks[currentWeekIdx]);
    if (map.getZoom() >= MARKER_ZOOM) loadMarkers(dir);
  }

  function onSlider(val) {
    currentWeekIdx = parseInt(val);
    if (weeks[currentWeekIdx]) loadWeek(weeks[currentWeekIdx]);
  }

  function toggleAnimate() {
    if (animTimer) stopAnimate();
    else startAnimate();
  }

  function startAnimate() {
    const btn = document.getElementById('anim-btn');
    btn.textContent = '⏸ Pause animation';
    btn.classList.add('playing');
    animTimer = setInterval(() => {
      currentWeekIdx = (currentWeekIdx + 1) % weeks.length;
      document.getElementById('week-slider').value = currentWeekIdx;
      loadWeek(weeks[currentWeekIdx]);
    }, 600);
  }

  function stopAnimate() {
    const btn = document.getElementById('anim-btn');
    btn.textContent = '▶ Play animation';
    btn.classList.remove('playing');
    if (animTimer) { clearInterval(animTimer); animTimer = null; }
  }

  Promise.all([loadAlltime(), loadWeeks(), loadTop()]);
</script>
</body>
</html>"""
