"""
Citibike Station Heatmap — Modal Fan-Out Pipeline

Processes 13+ years of NYC Citibike trip data in parallel.
Each container handles one zip file: download → unzip → aggregate → write Parquet.

Demonstrates: .map() fan-out, Modal Volumes, parallelism stats.

Run (subset):
  modal run citibike_pipeline.py

Run (full dataset):
  modal run citibike_pipeline.py -- --full

Check results:
  modal volume ls citibike-results
"""

import modal
import time
import io
import os
import zipfile
from pathlib import Path

app = modal.App("citibike-pipeline")

# we define our imports for the image here. 
# within each Modal function, we can then refer to the desired import with with image.imports()
image = (
    modal.Image.debian_slim(python_version="3.11")
    .uv_pip_install("polars", "httpx")
)

volume = modal.Volume.from_name("citibike-results", create_if_missing=True)
MOUNT_PATH = "/mnt/data"
PARTS_DIR = f"{MOUNT_PATH}/parts"


def _normalize_schema(df):
    """Map both pre-2020 and post-2020 Citibike column names to a unified schema."""
    with image.imports():
        import polars as pl

    col_map = {
        # Pre-2020 variants
        "starttime": "started_at",
        "Start Time": "started_at",
        "start station name": "start_station_name",
        "Start Station Name": "start_station_name",
        "start station latitude": "start_lat",
        "Start Station Latitude": "start_lat",
        "start station longitude": "start_lng",
        "Start Station Longitude": "start_lng",
        "end station name": "end_station_name",
        "End Station Name": "end_station_name",
        "end station latitude": "end_lat",
        "End Station Latitude": "end_lat",
        "end station longitude": "end_lng",
        "End Station Longitude": "end_lng",
    }

    rename = {old: new for old, new in col_map.items() if old in df.columns}
    if rename:
        df = df.rename(rename)

    needed = [
        "started_at", "start_station_name", "start_lat", "start_lng",
        "end_station_name", "end_lat", "end_lng",
    ]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        return None, f"missing columns: {missing}"

    return df.select(needed), None


@app.function(image=image, timeout=600, volumes={MOUNT_PATH: volume}, cpu=8, memory=16384)
def process_zip(zip_url: str) -> dict:
    """Download and process a single Citibike zip file into a Parquet part."""

    with image.imports():
        import polars as pl
        import httpx

    start = time.time()
    filename = zip_url.split("/")[-1].replace(".csv", "").replace(".zip", "")

    # Download
    try:
        with httpx.Client(timeout=180, follow_redirects=True) as client:
            resp = client.get(zip_url)
            resp.raise_for_status()
    except Exception as e:
        return {"url": zip_url, "rows": 0, "error": f"download failed: {e}"}

    # Unzip and parse
    frames = []
    try:
        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
            csv_names = [
                n for n in zf.namelist()
                if n.endswith(".csv") and "__MACOSX" not in n and not n.startswith(".")
            ]
            for name in csv_names:
                raw = io.BytesIO(zf.read(name))
                try:
                    df = pl.read_csv(raw, infer_schema_length=500, ignore_errors=True)
                except Exception as e:
                    print(f"  Skipping {name}: {e}")
                    continue

                df, err = _normalize_schema(df)
                if err:
                    print(f"  Skipping {name}: {err}")
                    continue
                frames.append(df)
    except Exception as e:
        return {"url": zip_url, "rows": 0, "error": f"unzip failed: {e}"}

    if not frames:
        return {"url": zip_url, "rows": 0, "error": "no valid CSVs in zip"}

    df = pl.concat(frames, how="diagonal_relaxed")

    # Parse start time → ISO week (e.g. "2023-W01")
    try:
        df = df.with_columns(
            pl.col("started_at")
            .str.to_datetime(strict=False)
            .dt.strftime("%G-W%V")
            .alias("week")
        )
    except Exception as e:
        return {"url": zip_url, "rows": 0, "error": f"datetime parse failed: {e}"}

    df = df.drop_nulls(subset=["week", "start_station_name"])

    # Cast lat/lng to float (may be strings in some files)
    df = df.with_columns([
        pl.col("start_lat").cast(pl.Float64, strict=False),
        pl.col("start_lng").cast(pl.Float64, strict=False),
        pl.col("end_lat").cast(pl.Float64, strict=False),
        pl.col("end_lng").cast(pl.Float64, strict=False),
    ])

    # Aggregate: starts
    starts = (
        df.drop_nulls(["start_station_name", "start_lat", "start_lng"])
        .group_by(["start_station_name", "start_lat", "start_lng", "week"])
        .agg(pl.len().cast(pl.UInt32).alias("trips"))
        .rename({
            "start_station_name": "station_name",
            "start_lat": "lat",
            "start_lng": "lng",
        })
        .with_columns(pl.lit("start").alias("direction"))
    )

    # Aggregate: ends
    ends = (
        df.drop_nulls(["end_station_name", "end_lat", "end_lng"])
        .group_by(["end_station_name", "end_lat", "end_lng", "week"])
        .agg(pl.len().cast(pl.UInt32).alias("trips"))
        .rename({
            "end_station_name": "station_name",
            "end_lat": "lat",
            "end_lng": "lng",
        })
        .with_columns(pl.lit("end").alias("direction"))
    )

    result = pl.concat([starts, ends])

    # Write part to volume
    os.makedirs(PARTS_DIR, exist_ok=True)
    out_path = f"{PARTS_DIR}/{filename}.parquet"
    result.write_parquet(out_path)
    volume.commit()

    elapsed = time.time() - start
    weeks = result["week"].unique().sort().to_list()

    return {
        "url": zip_url,
        "rows": len(result),
        "stations": result["station_name"].n_unique(),
        "week_range": f"{weeks[0]} → {weeks[-1]}" if weeks else "none",
        "processing_time_s": round(elapsed, 1),
    }


@app.function(image=image, timeout=600, volumes={MOUNT_PATH: volume})
def combine_results():
    """Merge all per-file Parquet parts into combined files."""
    with image.imports():
        import polars as pl

    start = time.time()
    part_files = list(Path(PARTS_DIR).glob("*.parquet"))

    if not part_files:
        print("No part files found. Run process_zip first.")
        return

    print(f"Combining {len(part_files)} part files...")
    frames = [pl.read_parquet(f) for f in part_files]
    combined = pl.concat(frames, how="diagonal_relaxed")

    # Weekly: sum trips across overlapping parts (shouldn't happen, but safe)
    weekly = (
        combined
        .group_by(["station_name", "lat", "lng", "direction", "week"])
        .agg(pl.col("trips").sum())
        .sort(["station_name", "direction", "week"])
    )
    weekly.write_parquet(f"{MOUNT_PATH}/stations_weekly.parquet")

    # All-time totals
    totals = (
        combined
        .group_by(["station_name", "lat", "lng", "direction"])
        .agg(pl.col("trips").sum())
        .sort("trips", descending=True)
    )
    totals.write_parquet(f"{MOUNT_PATH}/stations_total.parquet")

    volume.commit()

    elapsed = time.time() - start
    print(f"\nCombine complete in {elapsed:.1f}s")
    print(f"  Weekly rows:           {len(weekly):,}")
    print(f"  Station-direction pairs: {len(totals):,}")
    print(f"  Unique stations:       {totals['station_name'].n_unique():,}")

    print("\nTop 10 start stations (all-time):")
    top = totals.filter(pl.col("direction") == "start").head(10)
    for row in top.iter_rows(named=True):
        print(f"  {row['trips']:>8,}  {row['station_name']}")

    print("\nTop 10 end stations (all-time):")
    top = totals.filter(pl.col("direction") == "end").head(10)
    for row in top.iter_rows(named=True):
        print(f"  {row['trips']:>8,}  {row['station_name']}")


@app.local_entrypoint()
def main(full: bool = False):
    # This is from Lyft Citibike, publicly available data.
    BASE = "https://s3.amazonaws.com/tripdata"

    # Annual files 2013–2023
    annual_urls = [
        f"{BASE}/{year}-citibike-tripdata.zip"
        for year in range(2013, 2024)
    ]

    # Monthly files 2024–Feb 2026 (Citibike switched to monthly releases in 2024)
    monthly_urls = []
    for year in range(2024, 2027):
        for month in range(1, 13):
            if year == 2026 and month > 2:
                break
            monthly_urls.append(f"{BASE}/{year}{month:02d}-citibike-tripdata.zip")

    all_urls = annual_urls + monthly_urls

    # 2021–2025 dataset (3 annual + 24 monthly = 27 containers)
    subset_urls = (
        [f"{BASE}/{year}-citibike-tripdata.zip" for year in range(2021, 2024)] +
        [f"{BASE}/{year}{month:02d}-citibike-tripdata.zip"
         for year in range(2024, 2026) for month in range(1, 13)]
    )

    urls = all_urls if full else subset_urls
    mode = "FULL" if full else "SUBSET (Jan–Mar 2024)"

    print(f"Mode: {mode}")
    print(f"Processing {len(urls)} zip files via .map() fan-out...")
    print("=" * 60)

    wall_start = time.time()
    results = list(process_zip.map(urls, order_outputs=False))
    wall_elapsed = time.time() - wall_start

    successful = [r for r in results if "error" not in r]
    failed = [r for r in results if "error" in r]

    if successful:
        proc_times = [r["processing_time_s"] for r in successful]
        total_rows = sum(r["rows"] for r in successful)
        sum_work = sum(proc_times)

        print(f"\nFan-out results:")
        print(f"  Files processed:     {len(successful)}/{len(results)}")
        print(f"  Total rows produced: {total_rows:,}")
        print(f"  Wall-clock time:     {wall_elapsed:.1f}s")
        print(f"  Avg per-container:   {sum_work/len(proc_times):.1f}s")
        print(f"  Min per-container:   {min(proc_times):.1f}s")
        print(f"  Max per-container:   {max(proc_times):.1f}s")
        print(f"  Sum of all work:     {sum_work:.1f}s")
        print(f"  Parallelism factor:  {sum_work/wall_elapsed:.1f}x")
        print(f"  Cold start estimate: ~{wall_elapsed - max(proc_times):.1f}s")
        print()
        for r in sorted(successful, key=lambda x: x["url"]):
            name = r["url"].split("/")[-1]
            print(f"  ✓ {name}: {r['rows']:,} rows, {r['stations']} stations, {r.get('week_range', '?')}")

    if failed:
        print(f"\nFailed ({len(failed)}):")
        for r in failed:
            name = r["url"].split("/")[-1]
            print(f"  ✗ {name}: {r.get('error', 'unknown error')}")

    print("\nCombining parts into final Parquet files...")
    combine_results.remote()

    print("\nNext: modal serve citibike_web.py")
    print("=" * 60)
