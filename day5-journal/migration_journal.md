# Migration Journal: the-crunch EC2 → Modal

*This is the interview artifact. Authentic engineering notes, not marketing.*

---

## 1. What I Migrated

**Current state:** Bun server on EC2, deployed via GitHub Actions CI/CD
**Target state:** Modal web endpoints + GPU functions

### Architecture Diagrams
*(Paste Excalidraw exports or Mermaid diagrams here)*

**Before (EC2):**


**After (Modal):**


---

## 2. What Was Easy

- Web endpoints: (time to deploy, DX observations)
- GPU functions: (one decorator, which GPU types tested)
- Parallel fan-out: (modal.Function.map() observations)
- Image building: (how it compared to Docker)

---

## 3. What Was Hard

- Things that don't map 1:1:
- Auth in serverless context:
- Database connection patterns:
- Streaming/SSE:
- Workarounds needed:

---

## 4. What Stayed on AWS/External and Why

| Service | Stays/Moves | Why |
|---------|------------|-----|
| Supabase (Postgres) | Stays | |
| Mapbox | Stays | Client-side rendering |
| Anthropic API | Called from Modal | |
| Better Auth | ? | |
| Frontend (React) | Stays | |
| GitHub Actions | Modified | |

---

## 5. What I'd Tell a Customer Doing This

*(Honest advice — this is FDE thinking)*

-
-
-

---

## 6. Numbers

### Fan-Out Pipeline (Day 1)
- Items processed:
- Wall-clock time:
- Parallelism factor:
- Cold start:

### GPU Comparison (Day 2)
| GPU Type | Cold Start | Inference Latency | Cost/sec |
|----------|-----------|-------------------|----------|
| T4 | | | |
| A10G | | | |
| A100 | | | |

### K8s vs Modal Deploy (Day 3)
| Metric | K8s (minikube) | Modal |
|--------|---------------|-------|
| Time to deploy | | |
| Config files | | |
| Lines of code | | |
| Cold start | | |
| Debugging time | | |

### EC2 vs Modal Performance (Day 4)
| Metric | EC2 | Modal |
|--------|-----|-------|
| Request latency | | |
| Cold start | N/A (always on) | |
| Cost/hour | | |
