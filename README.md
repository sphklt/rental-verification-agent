# Rental Verification Agent

A consumer-facing AI agent that guides rental applicants through document verification via a chat interface. Built with FastAPI and the Anthropic API.

The agent collects and validates three items required to complete a rental application:
- Government-issued photo ID
- Income proof (monthly income ≥ 3× rent)
- Employment proof (current employment)

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                   Browser UI                          │
│         (static/index.html — SSE streaming)           │
└────────────────────────┬────────────────────────────┘
                         │ POST /chat  |  POST /upload
                         ▼
┌─────────────────────────────────────────────────────┐
│                   FastAPI (main.py)                   │
│  /chat   → StreamingResponse via agent loop           │
│  /upload → extract fields → submit_document           │
└────────────┬───────────────────────┬────────────────┘
             │                       │
             ▼                       ▼
┌─────────────────────┐   ┌─────────────────────────┐
│   Agent Loop        │   │   Extractor              │
│   agent/loop.py     │   │   tools/extractor.py     │
│                     │   │                          │
│  while not done:    │   │  Claude vision API       │
│    call Claude API  │   │  extracts structured     │
│    stream text      │   │  fields from uploaded    │
│    execute tools    │   │  image or PDF            │
└────────┬────────────┘   └─────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────┐
│                   Tool Layer                          │
│   tools/definitions.py  — schemas Claude sees        │
│   tools/handlers.py     — business logic             │
│                                                       │
│   get_application_status   check_income_sufficiency  │
│   submit_document          escalate_to_human         │
│                            complete_application       │
└────────────────────────┬────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────┐
│               Validators (pure functions)             │
│   validators/identity.py    — name match, expiry     │
│   validators/income.py      — amount, staleness      │
│   validators/employment.py  — employer, recency      │
└─────────────────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────┐
│                   State Store                         │
│                   state/store.py                      │
│                                                       │
│   _applications  — application data & verified flags  │
│   _histories     — conversation history per session   │
│   _locks         — per-application asyncio locks      │
│                                                       │
│   (in-memory — swap for Postgres + Redis in prod)     │
└─────────────────────────────────────────────────────┘
```

### Key design decisions

**State lives in the tool layer, not the prompt.**
The model never tracks what has been submitted in its head. It calls `get_application_status` to find out. This prevents hallucinated state and makes the workflow resumable.

**The agent loop is dumb — tools are smart.**
The loop drives the conversation. All business logic (validation rules, income math, escalation conditions) lives in tools. The model decides *what* to do; tools decide *whether it worked*.

**Two terminal tools, not prompt instructions.**
`escalate_to_human` and `complete_application` are tools that return `terminal=True`. The loop exits cleanly on a programmatic signal, not on a prompt instruction like "say goodbye when done."

**Per-application async locks.**
Concurrent requests for the same application are serialized via `asyncio.Lock` keyed by `application_id`. Requests for different applications are unaffected. In production, replace with Redis distributed locks.

**Streaming via SSE.**
The `/chat` endpoint returns a `StreamingResponse` with `text/event-stream`. Tool-use turns run silently; only text turns stream tokens to the browser.

**Document extraction via Claude vision.**
Uploaded files (images or PDFs) are base64-encoded and sent to Claude with a structured extraction prompt. The model returns a JSON object of fields that feeds directly into `submit_document`.

---

## Project structure

```
ai-agent/
├── main.py                  # FastAPI app — /chat, /upload, /health
├── requirements.txt         # Pinned dependencies
├── Dockerfile
├── .env.example
│
├── agent/
│   ├── loop.py              # Async agent loop with SSE streaming
│   └── prompt.py            # System prompt (built dynamically per application)
│
├── tools/
│   ├── definitions.py       # Tool schemas (what Claude sees)
│   ├── handlers.py          # Tool implementations
│   └── extractor.py         # Claude vision extraction for uploaded documents
│
├── state/
│   └── store.py             # In-memory application state, history, and locks
│
├── validators/
│   ├── identity.py          # ID validation (name match, expiry)
│   ├── income.py            # Income validation (amount, staleness)
│   └── employment.py        # Employment validation (employer, recency)
│
└── static/
    └── index.html           # Chat UI with file upload, SSE streaming, markdown rendering
```

---

## Getting started

### 1. Clone the repo

```bash
git clone <repo-url>
cd ai-agent
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
source venv/bin/activate      # macOS/Linux
venv\Scripts\activate         # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Add your Anthropic API key

Create a `.env` file in the project root (it is gitignored — never commit this file):

```bash
cp .env.example .env
```

Open `.env` and add your key:

```
ANTHROPIC_API_KEY=sk-ant-...
```

Get your key at [console.anthropic.com](https://console.anthropic.com) → API Keys → Create Key.

### 5. Start the server

```bash
uvicorn main:app --reload --port 8000
```

### 6. Open the UI

Go to [http://localhost:8000](http://localhost:8000) in your browser.

> **Note:** Open through the server URL, not by opening `static/index.html` directly — direct file access causes CORS errors.

### Alternative: run with Docker

```bash
docker build -t rental-agent .
docker run -p 8000:8000 --env-file .env rental-agent
```

---

## How a session works

1. The agent greets the applicant and checks what is already verified.
2. The applicant uploads documents using the 📎 button — selecting the document type first.
3. Uploaded files are sent to Claude's vision API, which extracts the relevant fields.
4. The extracted fields are validated (name match, expiry, income threshold, document staleness).
5. The agent responds after each upload, acknowledging the result and requesting the next document.
6. Once all three items are verified, the agent calls `complete_application` and the session ends.
7. Edge cases (self-employed income, no employment, repeated failures) trigger `escalate_to_human`.

---

## Production considerations

### Implemented

| Concern | What's in place |
|---|---|
| Rate limiting | `slowapi` — 30 req/min on `/chat`, 10 req/min on `/upload` |
| File size limit | 10 MB cap on uploads; returns HTTP 413 if exceeded |
| Concurrency | Per-application `asyncio.Lock` on both `/chat` and `/upload` |
| Agent safety | `MAX_TURNS = 10` guard prevents infinite tool-call loops |
| Context window | Sliding window of last 20 messages; always starts on a user turn |
| Input validation | `max_length=2000` on chat messages; allowlist on file MIME types |
| API timeouts | 30s timeout on all Anthropic API calls |
| Logging | Structured log lines at key events (turn, tool call, session end) |
| Dependencies | Fully pinned in `requirements.txt` |
| Deployment | `Dockerfile` included; production command omits `--reload` |

### Still needed before scale

| Concern | Current | Production |
|---|---|---|
| Application state | In-memory dict | Postgres |
| Conversation history | In-memory dict | Redis with TTL |
| Concurrency at scale | `asyncio.Lock` (single process) | Redis distributed lock (Redlock) |
| Authentication | None | Session tokens or JWT per applicant |
| Application creation | Hardcoded `APP-001` | API to create applications and route users |
| Multi-instance | Single server only | Stateless app + external state store |
