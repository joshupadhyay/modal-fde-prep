"""
Day 1 — Fan-Out Pipeline with modal.Function.map()

Goal: Process 50 items across 20+ containers in parallel.
Measure: cold start time, per-container time, total wall-clock time.

Run:
  modal run fan_out_pipeline.py
"""

import modal
import time
import hashlib

app = modal.App("fan-out-pipeline")

image = modal.Image.debian_slim(python_version="3.11").pip_install("httpx")


@app.function(image=image, timeout=120)
def process_item(item: dict) -> dict:
    """Process a single item in its own container.

    Replace this with your actual workload — resize images, hash content,
    call an API, etc.
    """
    start = time.time()

    url = item["url"]
    index = item["index"]

    # Simulate CPU work: hash the URL content multiple times
    content = url.encode()
    for _ in range(100_000):
        content = hashlib.sha256(content).digest()

    elapsed = time.time() - start
    return {
        "index": index,
        "url": url,
        "hash": content.hex()[:16],
        "processing_time_ms": round(elapsed * 1000, 1),
    }


@app.local_entrypoint()
def main():
    # Generate 50 items to process
    items = [
        {"index": i, "url": f"https://example.com/item/{i}"}
        for i in range(50)
    ]

    print(f"Processing {len(items)} items across containers...")
    print("=" * 60)

    # Time the entire fan-out
    wall_start = time.time()

    # modal.Function.map() fans out across containers
    results = list(process_item.map(items))

    wall_elapsed = time.time() - wall_start

    # Report results
    processing_times = [r["processing_time_ms"] for r in results]

    print(f"\nResults:")
    print(f"  Items processed:     {len(results)}")
    print(f"  Total wall-clock:    {wall_elapsed:.1f}s")
    print(f"  Avg per-container:   {sum(processing_times)/len(processing_times):.1f}ms")
    print(f"  Min per-container:   {min(processing_times):.1f}ms")
    print(f"  Max per-container:   {max(processing_times):.1f}ms")
    print(f"  Sum of all work:     {sum(processing_times)/1000:.1f}s")
    print(f"  Parallelism factor:  {sum(processing_times)/1000/wall_elapsed:.1f}x")
    print(f"\n  Cold start estimate: {wall_elapsed - max(processing_times)/1000:.1f}s")
    print("=" * 60)

    # Save timing data for interview reference
    timing_file = "timing_data.md"
    with open(timing_file, "w") as f:
        f.write("# Fan-Out Pipeline Timing Data\n\n")
        f.write(f"- **Date:** {time.strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"- **Items:** {len(results)}\n")
        f.write(f"- **Wall-clock:** {wall_elapsed:.1f}s\n")
        f.write(f"- **Avg per-container:** {sum(processing_times)/len(processing_times):.1f}ms\n")
        f.write(f"- **Min per-container:** {min(processing_times):.1f}ms\n")
        f.write(f"- **Max per-container:** {max(processing_times):.1f}ms\n")
        f.write(f"- **Parallelism factor:** {sum(processing_times)/1000/wall_elapsed:.1f}x\n")
        f.write(f"- **Cold start estimate:** {wall_elapsed - max(processing_times)/1000:.1f}s\n")

    print(f"\nTiming data saved to {timing_file}")
