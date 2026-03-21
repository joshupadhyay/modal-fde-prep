# Processing 20 GB in 137s

Modal's automatic fan-out feature via the `map()` function, with Polars. 

At 3M, one of the largest challenges with large data is the movement and processing of large data. Working in R&D meant building a proof of concept, getting approval, then immediately thinking of ways the PoC could break in production. What if we onboarded a new department with 10x the data? 100x?

In a production setting, developers have a few tricks - parallelize as much as possible, add robust autoscaling policies to handle bursts of traffic, and use a cloud provider with beefier compute power. Today I tested out Modal's autoscaling functionality, to compare it to my previous experiences with AWS Batch, and it was incredibly smooth.

## Citibike Data

In New York City, Citibikes are public rideshare bikes available all over the city. They're extremely popular, and are even more so in the summer. Citibike data is also freely available{adjust this and add link} since (???). 

I've always wondered: 

1) What's the most popular station to pull a bike from?
2) What's the most popular station to dock a bike?
Then I can avoid these.
3) How does this shape up by week?


## Data Pipeline & Processing

We first define a Modal Application, `citibike-pipeline`. Then at the top level, we define an image to run our Python script in and the relevant python packages.

For processing, we define a processing function `process_zip()` and wrap it with a modal decorator. Here, we also define compute requirements and timeouts. Due to Polars' multi-threaded CSV parsing and groupby, I opted for 8 CPU cores. The 16GB RAM was necessary — the 2023 annual zip expands from ~1.5GB compressed to ~8-12GB of raw CSV in memory. A GPU would add cost without helping here; this is a CPU-bound data processing job.

### Processing

How do I scale it up to 27 containers? It's as simple as `map()`. 

```python
@app.local_entrypoint()
def main():
    # Citibike public data: https://s3.amazonaws.com/tripdata
    # 2021–2023: annual zips. 2024–2025: monthly zips (Citibike switched format in 2024).
    BASE = "https://s3.amazonaws.com/tripdata"

    urls = (
        [f"{BASE}/{year}-citibike-tripdata.zip" for year in range(2021, 2024)] +
        [f"{BASE}/{year}{month:02d}-citibike-tripdata.zip"
         for year in range(2024, 2026) for month in range(1, 13)]
    )

    print(f"Processing {len(urls)} zip files via .map() fan-out...")
    wall_start = time.time()
    results = list(process_zip.map(urls, order_outputs=False)) # <----- RIGHT HERE!
    wall_elapsed = time.time() - wall_start
```

Did you miss that? Each `url` represents a Citibike data file. There are 27 total files between 2021-2025 due to monthly/yearly reports. Calling `map()` in a Modal Function means each file gets its own container! It's in the documentation under [parallel execution of inputs](https://modal.com/docs/guide/scale#parallel-execution-of-inputs).

> Modal's map() parallelizes input processing auto-magically.

It's incredibly smart to leverage the existing Python functions to make the user experience better. I wish this was a bit more clear in the [Taxi Data Analysis](https://arc.net/l/quote/ikrxkouk) on Modal's examples.

![Modal containers running in parallel](./assets/containers-running.png)

go containers, go!!

### Results

I asked Claude to time each container. We can divide the total container runtime by the actual wait time, to produce a 'parallelism factor'.

| Metric | Value |
|---|---|
| Files processed | 24 / 27 |
| Total rows produced | 534,110 |
| Wall-clock time | 137.1s |
| Avg per-container | 30.3s |
| Min per-container | 8.9s |
| Max per-container | 131.9s |
| Sum of all container runtimes | 726.7s |
| Parallelism factor | 5.3x |
| Cold start estimate | ~5.2s |

File size varied widely, so the variance in container runtimes was expected. With 27 simultaneous containers, we **sped up analysis by 5.3x!** Admittedly, 8 CPU cores and 16GB of RAM is light work for Modal. I'm most impressed by the speed of the container starts, the ease of the `map()` function

### Serving Results

This project taught me about `modal deploy` - Modal can serve FastAPI, as well?

The processed data was stored as `parquet`, a performant solution I can load into DuckDB at a later date. To nicely display the static analysis I used Claude to whip up an interactive frontend, also deployed on Modal. As the infrastructure is optimized to scale on demand, the website is serverless, much like a Vercel website. This website pulls from the processed data stored in the Modal Volume (think S3), meaning it's all self-contained in Modal. :)

See NYC's Citibike stations by week at [https://joshupad--citibike-web-serve.modal.run/](https://joshupad--citibike-web-serve.modal.run/).

<video autoplay loop muted playsinline>
  <source src="./assets/citibike-viz.mp4" type="video/mp4">
</video>
