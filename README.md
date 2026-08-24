# AI Meeting Summarizer

Upload a meeting recording and get back three things: a full text
transcript, a short human-readable summary, and a structured list of
key decisions and action items — extracted from the actual audio, not
templated or guessed.

```
audio file (.mp3/.wav/.m4a)
        │
        ▼
  POST /meetings  ── validate format/size, save file, create DB row (status: uploaded)
        │
        ▼  (background task, returns immediately)
  ASR provider  ── transcribe audio → full text transcript      (status: transcribing)
        │
        ▼
  LLM provider  ── transcript → {summary, key_decisions, action_items}   (status: summarizing)
        │
        ▼
  status: done  (or: failed, with which stage failed and why)
```

## Architecture

**Backend** — FastAPI + SQLAlchemy/SQLite.

- `POST /meetings` validates the upload (extension + size) *before*
  touching disk or the database, saves the file, creates a `Meeting`
  row, and schedules the actual work as a `BackgroundTask` — the
  request returns immediately with `{id, status: "uploaded"}` rather
  than blocking on transcription/summarization.
- The pipeline (`app/services/pipeline.py`) then drives the row through
  `uploaded → transcribing → summarizing → done`, or `failed` with a
  recorded `failed_stage` and `failure_reason` — so a client polling
  `GET /meetings/{id}` always has something meaningful to show, never
  a silently empty result.
- Every external API call (transcription, summarization) is wrapped
  in retry-with-backoff for transient errors (rate limits, timeouts,
  5xx) and a typed exception for everything else, so a real failure
  surfaces as a clear message instead of a stack trace or a stuck job.

**ASR and LLM are both behind provider interfaces**
(`app/services/asr/base.py`, `app/services/llm/base.py`) — the pipeline
only ever calls `.transcribe(path) -> str` and `.summarize(text) ->
MeetingSummary`, so the concrete implementation is a config choice, not
a code change. Two implementations of each ship in this repo:

| | Paid (OpenAI) | Free (local) |
|---|---|---|
| Transcription | `WhisperASRProvider` — OpenAI Whisper API | `LocalWhisperProvider` — [`faster-whisper`](https://github.com/SYSTRAN/faster-whisper), runs on-device, no network call |
| Summarization | `OpenAISummarizer` — GPT with JSON-schema-constrained structured output | `OllamaSummarizer` — a local model through [Ollama](https://ollama.com)'s OpenAI-compatible endpoint |
| Cost | ~$0.006/min audio (Whisper) + a fraction of a cent (`gpt-4o-mini`) | $0 |
| Quality (tested against a real 19-minute recording) | Accurate transcript, and the summarizer reliably distinguishes real decisions/action-items from ordinary conversation | Transcript accuracy was just as good (same underlying Whisper model, run locally); the smaller local LLM (`llama3:8b`) sometimes picked up a passing remark as an "action item" instead of correctly leaving the list empty — the JSON structure and pipeline behavior were identical either way |

Switching between them is one env var each (`ASR_PROVIDER`, `LLM_PROVIDER`)
— see [Setup](#setup) below. Long audio that exceeds Whisper API's
~24MB per-request limit is automatically split into chunks (preferring
cuts at silence so words aren't cut mid-syllable), transcribed
chunk-by-chunk, and reassembled in order; the local provider has no
such limit and transcribes the whole file directly.

**Frontend** — Vite + React + TypeScript + Tailwind. Upload a file
(drag-and-drop or file picker, with client-side format validation),
watch it move through processing stages via polling, and view the
transcript / summary / action items in tabs once done — or a clear
error with the failed stage and reason if something went wrong.

## Prompt Design

The summarization prompt (`app/services/llm/prompts.py`) is engineered,
not a one-liner — it explicitly:

- defines a **key decision** as an explicit resolution the group
  committed to, as opposed to an **action item**, a concrete task
  assigned to someone going forward — with a worked example of each,
  so ordinary discussion or a passing remark isn't promoted into either
  bucket;
- forbids fabricating an `owner` or `deadline` when the transcript
  doesn't name one (`null` instead of a guess), and forbids inventing
  decisions/action-items when the transcript has none (empty list,
  never padded with made-up content);
- accounts for multiple unlabeled speakers and informal/tangential
  exchanges, instructing the model to summarize only substantive
  discussion; and
- asks for a plain, decision-and-action-focused recap — the way an
  organizer would actually write it to attendees, not a scene-by-scene
  restatement of the conversation.

The response is constrained to a strict JSON schema
(`{summary, key_decisions, action_items: [{task, owner, deadline}]}`)
via OpenAI's structured-output mode (or, for the local path, JSON mode
plus the same Pydantic validation), so the backend never has to scrape
free text.

## Setup

### Backend

Requires **Python 3.11 or 3.12**. `pydub` depends on the stdlib `audioop`
module, which was removed in Python 3.13 (PEP 594); on 3.13+
`requirements.txt` pulls in the `audioop-lts` backport so the app still
runs, but 3.11/3.12 is the tested, supported configuration.

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Requires `ffmpeg` on PATH (used by `pydub` for audio chunking):
`brew install ffmpeg` (macOS) or `apt install ffmpeg` (Linux).

**Option A — OpenAI (paid, best quality).** Edit `.env`:

```
OPENAI_API_KEY=sk-...
ASR_PROVIDER=openai_whisper
LLM_PROVIDER=openai
```

**Option B — fully local (free, no API key needed).** Install
[Ollama](https://ollama.com), pull a model, and edit `.env`:

```bash
ollama pull llama3:8b
```

```
ASR_PROVIDER=local_whisper
LOCAL_WHISPER_MODEL_SIZE=base
LLM_PROVIDER=ollama
LLM_MODEL=llama3:8b
OLLAMA_BASE_URL=http://localhost:11434/v1
```

(`faster-whisper` downloads its model automatically on first use — no
manual setup beyond `pip install`.)

Then, either way:

```bash
PYTHONPATH=. uvicorn app.main:app --reload --port 8000
```

Run tests: `PYTHONPATH=. pytest -v` — 52 tests, none of which call a
real API (every provider is exercised against a mocked client
boundary).

### Frontend

Requires **Node 20+**.

```bash
cd frontend
npm install
cp .env.example .env   # VITE_API_BASE_URL defaults to http://localhost:8000
npm run dev
```

Open `http://localhost:5173`.

## Environment Variables

| Variable | Where | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | backend/.env | Auth for Whisper/GPT calls (only needed with the OpenAI provider) |
| `ASR_PROVIDER` | backend/.env | `openai_whisper` or `local_whisper` |
| `WHISPER_MODEL` | backend/.env | OpenAI Whisper model name (`openai_whisper` only) |
| `LOCAL_WHISPER_MODEL_SIZE` | backend/.env | `faster-whisper` model size — `base`/`small`/`medium`/... (`local_whisper` only) |
| `LLM_PROVIDER` | backend/.env | `openai` or `ollama` |
| `LLM_MODEL` | backend/.env | Model name for whichever `LLM_PROVIDER` is selected |
| `OLLAMA_BASE_URL` | backend/.env | Ollama's OpenAI-compatible endpoint (`ollama` only) |
| `MAX_UPLOAD_SIZE_MB` | backend/.env | Upload size limit enforced at the API |
| `AUDIO_STORAGE_DIR` | backend/.env | Where uploaded audio files are stored on disk |
| `DATABASE_URL` | backend/.env | SQLAlchemy connection string |
| `VITE_API_BASE_URL` | frontend/.env | Backend URL the frontend calls |

## API

| Endpoint | Behavior |
|---|---|
| `POST /meetings` (multipart, field `file`) | `201 {id, status}` immediately; `415` unsupported extension, `413` oversized file |
| `GET /meetings` | List of `{id, filename, status, created_at}` |
| `GET /meetings/{id}` | Full record — status, transcript, summary, key_decisions, action_items, and (if failed) failed_stage/failure_reason |
| `DELETE /meetings/{id}` | `204`, removes the DB row and the stored audio file |

## Testing

`backend/tests/` covers every module: upload validation, audio
chunking (boundary math and reassembly), both ASR providers, both LLM
providers, the pipeline's status transitions on success and on a
failure injected at each stage, and the API routes end-to-end via
`TestClient`. All 52 tests mock the provider boundary (the actual
OpenAI/Ollama client call) rather than hitting a network, so the suite
is fast and has no external dependency or cost.

The pipeline has also been run against a real ~19-minute audio
recording through both provider paths: the OpenAI path failed cleanly
on a quota-exhausted key with a clear, correctly-staged error message
(proving the failure-handling path works under a genuine API error,
not just a mocked one); the fully local path (`faster-whisper` +
`llama3:8b`) produced a real transcript, summary, and action items
end-to-end with zero cost, with the accuracy caveat noted in the
[Architecture](#architecture) table above.

## Known Limitations

- No speaker diarization — the ASR step doesn't identify distinct
  speakers, so `owner` on an action item is only populated when a
  speaker is *named* in the transcript itself, never inferred from
  voice identity.
- Single-process background task, not a durable job queue — if the
  backend process is killed mid-job, that job stays at its last
  recorded status and won't auto-resume on restart.
- Tuned for English audio; Whisper supports other languages, but
  summarization prompt quality hasn't been validated beyond English.
- The free local LLM path trades off summary/action-item precision for
  zero cost — see the Architecture table above for what that looks
  like on a real recording.
