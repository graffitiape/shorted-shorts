# Media Hub

Media Hub is a complete, localhost-only workflow for turning long-form YouTube videos that you own or have permission to use into vertical social-media clips. It retrieves captions or transcribes locally, asks your ChatGPT-authenticated local Codex installation to identify faithful excerpts, keeps a human review step, and renders branded MP4 files with FFmpeg.

It does not use `OPENAI_API_KEY`, cloud hosting, a hosted database, Redis, Docker, or third-party SaaS infrastructure beyond public/unlisted YouTube access and your existing Codex login. The server binds to `127.0.0.1` by default.

## What it includes

- React, TypeScript, Vite, Tailwind CSS, shadcn-style Radix components, React Router, and TanStack Query
- FastAPI, Pydantic, SQLAlchemy 2, Alembic, and SQLite in WAL mode
- Durable SQLite job queue with atomic claims, heartbeats, and stale-job recovery
- Strict YouTube-only URL validation and yt-dlp metadata/media access
- Manual YouTube captions, then automatic captions, then CPU-compatible faster-whisper fallback
- Official `openai-codex` Python SDK using the locally installed, ChatGPT-authenticated Codex CLI
- Validated structured AI results, one correction retry, adaptive transcript chunking, and a mock provider for tests
- Human-editable candidates and manual transcript boundary selection
- 1080 × 1920 H.264/AAC MP4 rendering, fit-with-blur and center-crop framing, ASS subtitles, and logo overlay
- Local clip library, browser preview/download, cache cleanup, storage health, rotating structured logs, and ZIP backups

Media Hub is deliberately limited to faithful extraction, summarization, organization, and repackaging of source material. It does not implement voter profiling, demographic targeting, personalized persuasion, audience manipulation, or persuasion scoring.

## Prerequisites

- Python 3.12 or newer
- Node.js 22 or newer
- FFmpeg with `libx264` and `libass`
- Codex CLI, authenticated with your ChatGPT account
- Internet access to YouTube while importing or downloading a source

### macOS

Install common prerequisites with Homebrew:

```bash
brew install python@3.12 node ffmpeg
npm install -g @openai/codex
codex login
```

### Ubuntu/Debian

Use a current Python/Node source appropriate for your distribution, then install FFmpeg and Codex:

```bash
sudo apt update
sudo apt install ffmpeg python3.12 python3.12-venv
npm install -g @openai/codex
codex login
```

### Windows

Install Python 3.12+, Node.js 22+, FFmpeg, and Codex. Ensure `py`, `node`, `npm`, `ffmpeg`, and `codex` are available in PowerShell:

```powershell
npm install -g @openai/codex
codex login
```

Confirm the installation:

```bash
python3 --version
node --version
ffmpeg -version
codex --version
codex login status
```

## Installation and startup

On macOS or Linux:

```bash
./scripts/install.sh
./scripts/start.sh
```

On Windows PowerShell:

```powershell
.\scripts\install.ps1
.\scripts\start.ps1
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The normal server serves the compiled frontend and API from this single same-origin address. No Node development server is needed after the frontend is built.

The start script creates the Python virtual environment when needed, installs dependencies, builds the frontend when missing, applies Alembic migrations, starts one local worker, starts FastAPI on `127.0.0.1`, and opens the browser where supported.

Stop macOS/Linux with `Ctrl+C` in the server terminal or from another terminal:

```bash
./scripts/stop.sh
```

On Windows, close the API server window; `stop.ps1` also stops a recorded worker process:

```powershell
.\scripts\stop.ps1
```

## Codex authentication and AI routing

Authentication remains entirely owned by the official local Codex installation:

```bash
codex login
codex login status
```

Media Hub does not copy browser cookies, OAuth tokens, ChatGPT credentials, or Codex secrets into SQLite or the repository. `GET /api/v1/ai/status` uses `codex login status`, which does not consume model quota. The **Check Codex** button performs one very small structured request.

Runtime analysis uses the official `openai-codex` Python SDK and explicitly selects the `codex` executable found on your path. Every request runs as an ephemeral thread in a new isolated temporary directory with read-only sandboxing, network disabled by that sandbox preset, and all approvals denied. The repository is not the Codex working directory. Prompts only contain timestamped text, and every response must match a Pydantic-generated JSON schema. Invalid structured output gets one correction retry and is otherwise discarded. The transcript remains available for manual clipping if analysis fails.

Configuration defaults to:

```env
AI_PROVIDER=codex
CODEX_MODEL=
```

An empty `CODEX_MODEL` uses your Codex installation's normal/default model behavior. Tests set `AI_PROVIDER=mock` and do not use Codex allowance.

## Workflow

1. Choose **Add YouTube Video** and paste a supported `youtube.com` or `youtu.be` URL.
2. Confirm that you own the video or have permission to process and republish it.
3. Media Hub retrieves metadata before downloading full media and rejects sources longer than the configured limit.
4. It tries manual captions, automatic captions, and then local Whisper.
5. The worker stores a normalized timestamped transcript and queues Codex analysis.
6. Review suggested clips or search the transcript and create a manual candidate. Check the first and last subtitle lines to select a continuous spoken excerpt; all lines between them are included. Uncheck an edge to trim, or use a line’s Start / End buttons. Use **Trim by subtitles** on a suggestion to adjust it the same way. Selection stays in sync with editable timestamps and the selected-speech preview; searching never drops selected lines.
7. Click **Render clip** to open **Review & render clip**. Select subtitle lines or edit the start/end times, correct mistakes directly in each included subtitle, and review the live subtitle preview. Choose the title, caption, framing, subtitles, and logo, then click **Start rendering**. Opening the popup does not queue a render; Cancel discards the popup changes.
8. Preview, download, or open the finished MP4 from **Clips**.
9. Delete a source from its library card or detail page when it is no longer needed. The confirmation removes its transcript, suggestions, generated clips, queued work, and local media artifacts.

Subtitles use the source transcript with any corrections you make in the render popup. Corrections are stored with that clip and used by FFmpeg; they do not overwrite the original transcript or affect other clips. AI-written titles and captions are never substituted into spoken subtitles. Changing the selected range keeps text edits in the popup, but only corrections inside the final range are submitted.

## Configuration

Copy the example when you want to change defaults:

```bash
cp .env.example .env
```

Important values:

```env
HOST=127.0.0.1
PORT=8000
DATABASE_PATH=./data/mediahub.db
MEDIA_ROOT=./media
AI_PROVIDER=codex
CODEX_MODEL=
WHISPER_MODEL=small
MAX_VIDEO_DURATION_MINUTES=90
MAX_AI_CANDIDATES=8
TRANSCRIPT_CHUNK_MINUTES=15
MIN_CLIP_DURATION_SECONDS=15
MAX_CLIP_DURATION_SECONDS=90
SOURCE_VIDEO_CACHE_ENABLED=true
SOURCE_VIDEO_RETENTION_HOURS=24
WORKER_POLL_INTERVAL_SECONDS=2
```

Supported Whisper values are `tiny`, `base`, `small`, `medium`, and `large-v3`. Models download on first use. CPU transcription works and may be slow for larger models; `small` is the default balance. Set `tiny` or `base` for faster low-resource operation.

The application validates Host headers, has no wildcard CORS policy, LAN discovery, tunnel, login system, or remote-access feature. `HOST=0.0.0.0` is only available as an explicit developer override and is not recommended.

## Development

Convenience targets:

```bash
make install
make dev
make test
make migrate
make build
make start
make stop
make backup
```

`make dev` runs Vite with hot reload on `http://127.0.0.1:5173`, FastAPI on `http://127.0.0.1:8000`, and the local worker. Vite proxies `/api` to FastAPI.

Apply database migrations directly with:

```bash
cd backend
.venv/bin/alembic upgrade head
```

Windows equivalent:

```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
```

Build the production frontend:

```bash
cd frontend
npm run build
```

## Tests

The standard suite is offline: YouTube, Codex, and internet access are mocked or avoided. It covers URL rules, duration validation, transcript normalization, subtitle shifting and ASS generation, candidate limits, durable jobs and stale recovery, mock AI, malformed structured results, branding overlay, FFmpeg output, and a mock end-to-end transcript-to-MP4 workflow.

```bash
make test
```

Run the frontend subtitle-selection tests with:

```bash
cd frontend
npm test
```

Run the optional one-request authenticated Codex check only when intended:

```bash
cd backend
RUN_CODEX_INTEGRATION_TESTS=1 .venv/bin/python -m pytest tests/test_codex_integration.py
```

## Local data and media

- Database: `data/mediahub.db`
- Rotating structured logs: `data/logs/media-hub.log`
- Brand logo: `media/brand/`
- Disposable source cache: `media/cache/{video_id}/`
- Finished clips: `media/clips/{clip_id}.mp4`
- Thumbnail storage area: `media/thumbnails/`
- Normalized transcript snapshots: `media/transcripts/{video_id}.json`
- Disposable processing files: `media/temp/`

The repository ignores real databases, transcripts, brand assets, source downloads, generated clips, logs, and backups.

Change the organization name, logo, colors, subtitle size, and subtitle position under **Brand**. Uploaded PNG, JPG, and WEBP logos are validated and stored locally. Transparent PNG is supported. Logo overlay is optional per clip.

Use **Settings → Storage → Clear Temporary Cache** to remove temporary files and downloaded source cache. This never deletes finished clips. Source cache is also eligible for cleanup after `SOURCE_VIDEO_RETENTION_HOURS`; finished clips are never automatically deleted.

## Backups

Create a consistent SQLite snapshot plus brand assets, transcripts, and finished clips:

```bash
cd backend
.venv/bin/python -m app.backup
```

or use **Settings → Create Backup**. Output is written to:

```text
backups/mediahub-YYYY-MM-DD-HHMM.zip
```

Disposable source cache is intentionally excluded.

## Troubleshooting

### YouTube metadata or download failures

- Confirm the URL points to public or unlisted YouTube content.
- Private/authenticated videos and browser-cookie importing are intentionally unsupported.
- Update yt-dlp: `backend/.venv/bin/python -m pip install --upgrade yt-dlp`.
- YouTube may temporarily rate-limit your connection; retry later.
- Restart Media Hub after dependency or downloader changes so the background worker reloads them.
- If ingestion already failed, delete that video in Media Hub and add its URL again after restarting.
- Videos longer than `MAX_VIDEO_DURATION_MINUTES` are rejected before full source download.

### Captions and Whisper

- “No captions were available” is informational; local Whisper starts automatically.
- The first Whisper use downloads the selected model and can take time.
- Choose `WHISPER_MODEL=tiny` for a faster diagnostic run.
- Check free disk space and `data/logs/media-hub.log` if transcription fails.

### FFmpeg

- Run `ffmpeg -version` and confirm the build includes `libx264` and `libass`.
- macOS: `brew reinstall ffmpeg`.
- Ubuntu/Debian: `sudo apt install --reinstall ffmpeg`.
- Windows: ensure the FFmpeg `bin` directory is on `PATH`, then reopen PowerShell.
- Failed renders preserve the candidate and transcript so you can retry after fixing FFmpeg.

### Codex

- Run `codex --version` and `codex login status`.
- If authentication is required, run `codex login` outside Media Hub.
- Do not add `OPENAI_API_KEY`; Media Hub intentionally uses ChatGPT-authenticated local Codex.
- If the CLI moved, ensure the same terminal that starts Media Hub can find `codex` on `PATH`.
- A Codex failure never removes the transcript; use manual clip creation or retry analysis.

### Database is locked or a job was interrupted

SQLite uses WAL, foreign keys, a 30-second busy timeout, and short write transactions. Only one worker is started by default. A second worker cannot atomically claim the same queued job. Jobs with stale heartbeats are requeued when a worker starts.

### Updating dependencies

Re-run installation:

```bash
./scripts/install.sh
```

or on Windows:

```powershell
.\scripts\install.ps1
```

Review dependency changes before committing updated lockfiles. Generated media and real transcripts must never be committed.

## Architecture

```text
Browser on 127.0.0.1:8000
        │
        ├── compiled React SPA
        └── FastAPI /api/v1
                │
                ├── SQLite + local media folders
                └── queued jobs
                       │
                       └── local worker
                            ├── yt-dlp
                            ├── faster-whisper
                            ├── Codex SDK → local authenticated Codex
                            └── FFmpeg + ASS + logo overlay
```

FastAPI requests only validate and persist work; yt-dlp, Whisper, Codex, and FFmpeg run in the worker. Browser refreshes do not lose progress because job and media state is stored in SQLite.

## Current MVP limitations

- YouTube only; no arbitrary upload or other video services
- Public/unlisted videos only, without browser cookies
- One local user and one worker by default
- CPU Whisper can be slow
- Center-based framing only; no face tracking or full timeline editor
- Phrase/sentence subtitles, not word-by-word animation
- No publishing, scheduling, analytics, user accounts, or cloud hosting
