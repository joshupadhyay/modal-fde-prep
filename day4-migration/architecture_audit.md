# the-crunch Architecture Audit

## Current Architecture (EC2)

### Compute
- **Server:** Bun server on EC2 instance
- **Deployment:** GitHub Actions CI/CD → EC2

### Database
- **Supabase (Postgres):** conversations, messages, user data

### External APIs
- **Anthropic:** AI chat generation (Claude)
- **Exa:** Venue search
- **Mapbox:** Map rendering (client-side)

### Auth
- **Better Auth:** Email/password, social auth (Twitter)

### Frontend
- **React** (Bun-served, single index.html with HMR in dev)

### API Routes (from src/server.ts)
| Route | Method | Description | Compute-Heavy? |
|-------|--------|-------------|----------------|
| `/api/mapbox-token` | GET | Returns Mapbox token | No |
| `/api/chat/create` | POST | Creates conversation | No (DB write) |
| `/api/chat/conversations` | GET | Lists conversations | No (DB read) |
| `/api/chat/conversations/:id` | GET | Gets messages | No (DB read) |
| `/api/chat/send` | POST | Streams AI response | **Yes** (Anthropic API) |
| `/api/auth/*` | * | Better Auth routes | No |

---

## Target Architecture (Modal)

### What Moves to Modal
- [ ] `/api/chat/send` → Modal GPU function (or CPU with Anthropic API call)
- [ ] Any batch/background processing → `modal.Function.map()`
- [ ] Web endpoints for API routes → `@modal.web_endpoint`

### What Stays
- [ ] **Supabase** — database stays external (Modal connects via URL)
- [ ] **Mapbox** — client-side, no change
- [ ] **Frontend** — stays on Vercel/EC2/wherever
- [ ] **Anthropic API** — called from Modal functions instead of EC2

### What Changes
- [ ] Auth: Better Auth session management needs rethinking for serverless endpoints
- [ ] Database connections: connection pooling in serverless context
- [ ] Streaming: Modal web endpoint SSE support

---

## Architecture Diagrams

*(Draw in Excalidraw, paper, or Mermaid — paste/link here)*

### Current State (EC2)


### Target State (Modal)


---

## Migration Journal

### What moved easily and why


### What needed rethinking


### What broke and how I fixed it


### What's genuinely better on Modal


### What's genuinely harder or missing on Modal


### What I'd tell a customer doing this migration

