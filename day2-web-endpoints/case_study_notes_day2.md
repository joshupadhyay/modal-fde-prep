# Case Study Notes — Day 2

---

## Substack (Media/Publishing)
**Link:** https://modal.com/blog/substack-case-study

**(a) Workload:**

**(b) Migrated from:**

**(c) Pain point solved:**

**(d) FDE probably helped with:**

---

## Ramp (Fintech)
**Link:** https://modal.com/blog/ramp-case-study

**(a) Workload:**

**(b) Migrated from:**

**(c) Pain point solved:**

**(d) FDE probably helped with:**

---

## GPU Type Comparison (the-crunch AI endpoint)

| GPU Type | Cold Start (s) | Inference Latency (ms) | Cost/sec | Notes |
|----------|---------------|----------------------|----------|-------|
| T4       |               |                      |          |       |
| A10G     |               |                      |          |       |
| A100     |               |                      |          |       |

---

## Modal Image vs Docker Image Comparison

| Aspect | Docker | Modal |
|--------|--------|-------|
| Build mechanism | Layer-based (each instruction = layer) | |
| Caching | Layer cache, invalidates downstream | |
| Cold start impact of size | | |
| When to use `from_dockerfile()` | N/A | |
| When to build from scratch | N/A | |
