# Modal Platform Primitives — Study Notes

Fill in as you read the docs. Goal: explain each from memory by end of day.

---

## Functions (`@modal.function`)
**How it works:**

**Lifecycle:**

**Retries:**

---

## Images
**How Modal builds/caches images:**

**Difference from Docker layers (snapshots + lazy loading):**

---

## Volumes
**What they are:**

**Persistence across invocations:**

---

## Secrets
**How they work:**

**vs environment variables:**

---

## GPU
**Types available:**

**How to request:**

**Cold start behavior per GPU type:**

---

## Web Endpoints (`@modal.web_endpoint`)
**How they work:**

**ASGI/WSGI support:**

---

## Scheduling (`modal.Cron`)
**How it works:**

---

## Scaling
**`concurrency_limit`:**

**`allow_concurrent_inputs`:**

**`modal.Function.map()`:**

---

## Key Insight: How does Modal's container model differ from Docker? From K8s pods?

