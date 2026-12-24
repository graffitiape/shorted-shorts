# Media Hub

Media Hub is a complete, localhost-only workflow for turning long-form YouTube videos that you own or have permission to use into vertical social-media clips. It retrieves captions or transcribes locally, asks your selected CLI (Codex or Claude Code) to identify faithful excerpts, keeps a human review step, and renders branded MP4 files with FFmpeg.

It does not use `OPENAI_API_KEY`, cloud hosting, a hosted database, Redis, Docker, or a paid publishing service. Instagram publishing is optional and uses Meta’s API directly. The server binds to `127.0.0.1` by default.

## What it includes

- React, TypeScript, Vite, Tailwind CSS, shadcn-style Radix components, React Router, and TanStack Query
- FastAPI, Pydantic, SQLAlchemy 2, Alembic, and SQLite in WAL mode
- Durable SQLite job queue with atomic claims, heartbeats, and stale-job recovery
- YouTube-only video imports with yt-dlp metadata/media access
- Editable Demokracia Sot! posts from prompts, public articles, video excerpts and finished clips
- Manual YouTube captions, then automatic captions, then CPU-compatible faster-whisper fallback
- Switch between the Codex SDK and Claude Code CLI in Settings
- Validated structured AI results, one correction retry, adaptive transcript chunking, and a mock provider for tests
- Human-editable candidates and manual transcript boundary selection
- 1080 × 1920 H.264/AAC MP4 rendering, fit-with-blur and center-crop framing, ASS subtitles, and logo overlay
- Local Instagram Reel drafts with editable captions, video preview, and optional publishing after confirmation
- Local clip library, browser preview/download, cache cleanup, storage health, rotating structured logs, and ZIP backups

Media Hub is deliberately limited to faithful extraction, summarization, organization, and repackaging of source material. It does not implement voter profiling, demographic targeting, personalized persuasion, audience manipulation, or persuasion scoring.

## Prerequisites

- Python 3.12 or newer
- Node.js 22 or newer
- FFmpeg with `libx264` and `libass`
- A signed-in Codex CLI or [Claude Code CLI](https://code.claude.com/docs/en/quickstart) for AI features
- Internet access to YouTube while importing or downloading a source

The platform examples use Codex. For Claude, install Claude Code and run `claude auth login`, then skip the Codex commands.

### macOS

Install common prerequisites with Homebrew:

```bash
brew install python@3.12 node ffmpeg
npm install -g @openai/codex
codex login
```

### Ubuntu/Debian

Use a current Python/Node source appropriate for your distribution, then install FFmpeg and your chosen CLI. For example:

```bash
sudo apt update
sudo apt install ffmpeg python3.12 python3.12-venv
npm install -g @openai/codex
codex login
```

### Windows

Install Python 3.12+, Node.js 22+, FFmpeg and your chosen CLI. Make sure these are available in PowerShell. For Codex, run the following commands.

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

## AI provider and authentication

Open **Settings → AI provider** to select **Codex** or **Claude CLI**. Your selection applies to new requests and video analysis jobs without restarting the app. The choice is stored beside the database in `mediahub.ai-provider` and takes precedence over the initial `AI_PROVIDER` value. Mock mode always stays offline. Changing provider does not rewrite existing posts or switch a running request.

Sign in through the corresponding CLI in Terminal. Media Hub uses the CLI's own authentication and stores no AI credentials. For Codex use `codex login` and `codex login status`. For Claude use `claude auth login` and `claude auth status`. Selecting a provider checks sign-in locally. **Check connection** sends a small structured test request.

The selected provider receives the relevant prompt and source text, including transcript excerpts or article text. Both providers use a temporary working directory, shared editorial prompts and Pydantic validation with one correction retry. Codex uses a read-only ephemeral SDK thread. Claude runs in [print mode](https://code.claude.com/docs/en/headless) with prompts on stdin, no built-in tools, no external MCP servers, hooks disabled and session persistence off. A failed request never triggers a switch to the other provider.

`AI_PROVIDER` defaults to `codex`. Set it to `claude` for a Claude-first installation or `mock` for offline tests. Leave `CODEX_MODEL` and `CLAUDE_MODEL` empty for CLI defaults or set a model supported by that CLI.

## Workflow

### Editorial style

Choose **Journalistic** for neutral reporting, **Curiosity** (default) for a question or surprising detail, **Bold** for direct language, **Human** for personal experiences, **Investigative** for evidence and open questions, or **Explainer** for plain-language context.

The style guides clip selection, titles and captions when processing a video or choosing **Analyze again**. Automatic short drafts inherit the video’s style. Changing the video setting leaves existing drafts and rendered clips intact.

In **Posts**, the style applies to the whole draft, including new carousel pages. To restyle existing text, choose a scope in **Edit with a prompt**, leave the instruction blank and choose **Preview style**. Review the suggestions, apply the ones you want and save. Saving a style alone keeps the original text.

### Video workflow

1. Choose **Add YouTube Video** and paste a supported `youtube.com` or `youtu.be` URL. The default source limit is two hours. In **Clip prompt**, describe what to look for or skip, such as “Find exchanges about housing costs. Skip the opening remarks.” The prompt is saved with the video. You can edit or clear it before choosing **Analyze again**. Optionally check **Clickbait focus** to favor excerpts with a strong opening and a payoff in the clip. This setting starts off and is saved per video. Change it beside **Analyze again** to replace AI suggestions while keeping manual picks and rendered clips.
2. Confirm that you own the video or have permission to process and republish it.
3. Media Hub retrieves metadata before downloading full media and rejects sources longer than the configured limit.
4. It tries manual captions, automatic captions, and then local Whisper.
5. The worker stores a normalized timestamped transcript and queues analysis with the selected provider.
6. Review suggested clips or search the transcript and create a manual candidate. Check the first and last subtitle lines to select a continuous spoken excerpt; all lines between them are included. Uncheck an edge to trim, or use a line’s Start / End buttons. Use **Trim by subtitles** on a suggestion to adjust it the same way. Selection stays in sync with editable timestamps and the selected-speech preview; searching never drops selected lines.
7. Click **Render clip** to open **Review & render clip**. Select subtitle lines or edit the start/end times, correct mistakes directly in each included subtitle, and review the live subtitle preview. Choose the title, caption, framing, subtitles, and logo, then click **Start rendering**. Opening the popup does not queue a render; Cancel discards the popup changes.
8. Preview, download, or open the finished MP4 from **Clips**.
9. Choose **Open post** on a finished clip to review its editable branded post.
10. Delete a source from its library card or detail page when it is no longer needed. The confirmation removes its transcript, suggestions, generated clips, queued work, and local media artifacts.

The subtitle editor moves short sentence openings onto the next line when the speech continues without a pause. For example, “Por po” after a full stop joins “shikojmë…” in the next cue. The shared boundary uses an estimate of up to 0.7 seconds because the transcript has cue times. Clip start and end times stay fixed. Preview the cut to check the timing.

Subtitles automatically skip standalone hesitations such as “Ë?”, “ëh” and “hmm”, common sound labels such as “[të qeshura]”, and YouTube speaker markers such as `>>`. A line containing only noise leaves a gap in the subtitles. Audio stays unchanged. When you open the clip or video post editor with subtitles enabled, the app sends the selected subtitle text to the configured Codex or Claude provider. It automatically fixes clear grammar and spelling mistakes while keeping the speaker’s conversational phrasing. Sentences can flow across screens, with light punctuation and no added dialogue quotes or colons. Extending the cut checks newly included lines with the surrounding selection for context. Review names and technical terms before export. Restore any line, or use **Check grammar** for a second pass with reviewable suggestions. **Skip** lets you edit immediately. If the provider fails, the editor keeps your current text and offers **Retry**. The original timing and source transcript stay intact.

Subtitles use the source transcript with any corrections you make in the render popup. Corrections are stored with that clip and used by FFmpeg; they do not overwrite the original transcript or affect other clips. AI-written titles and captions are never substituted into spoken subtitles. Changing the selected range keeps text edits in the popup, but only corrections inside the final range are submitted.

## Branded posts

Every finished short gets an editable 4:5 draft in **Posts**. Existing shorts are added when the worker starts. The draft uses the title, caption, channel, current date and a frame from the short. This step runs locally without AI or publishing. A deleted draft stays deleted. **Open post** on a clip opens its linked draft. Use **Posts → Clip** to make another version.

Click the play button on a short to preview its audio and video inside the same cover layout as an article. Click its headline to edit. For fit/blur clips the post uses the central landscape area and draws subtitles above the post logo. The original vertical MP4 stays in **Clips**.

Open **Posts** to start another draft or choose **Create post** on a library video.

1. Paste one public HTTP(S) article URL into **Prompt or article**, optionally followed by a writing request. You can also enter an idea or paste the article text. For example, try “Summarize the story in Albanian with a short headline and two paragraphs.” If a page requires a login, JavaScript or a subscription, remove the URL and paste text you may use. The app tries to import the page’s lead image.
2. For a video, choose a suggested excerpt or enter start and end seconds. A finished clip uses its saved range, subtitle corrections and rendered MP4. **Generate post** sends the prompt and extracted text to your configured AI provider. **Write manually** skips AI. Reading a URL and downloading missing source footage still require a connection.
3. Edit the headline, caption, credit and date. Use **Dark** or **Light** for the matching Demokracia Sot! logo. Pick the cover frame in seconds from the start of your excerpt or upload a JPEG, PNG or WebP up to 8 MB. Cover replacements save immediately. **Save changes** stores the other edits in SQLite.
4. Check the facts, attribution, crop and image permissions. Choose **Download JPG** and **Copy caption**. For video posts, **Render MP4** builds a playable download with the headline, logo and original excerpt audio. It uses the moving footage even when the JPG has a different cover. Keep the editor open during rendering.

### Subtitles in video posts

**Show subtitles** starts on for both shorts and source excerpts with a transcript, even if the original short was rendered without captions. Posts use the original cue times and any corrections saved with the short. **Edit subtitles** changes individual lines for this post. Automatic grammar checks preserve existing clip and post edits. Use **Save changes** to keep corrections in the library. Trimming preserves the other lines so they return when you expand the cut.

In a video post, raise **Vertical position** to move the subtitles above a TV banner. Enabling **Subtitle background** adds a dark panel behind the words at 45% opacity. Adjust the opacity while playing or paused. **Reset style** restores the original low position and clear background. **Save changes** keeps the settings for this post.

The library player, editor and **Render MP4** show the subtitles. JPG covers and carousel images stay unchanged. Existing MP4s retain any previously burned text. Export again to get the updated post.

### Trim a video post

Open a video post under **Posts**. On the cover, drag the left or right handle under **Trim video** to remove the beginning or end. Times start at the beginning of the original excerpt. Use arrow keys for 0.1-second adjustments. **Preview cut** plays the selected range. **Save post** saves all edits, including the trim, and **Reset trim** restores the full range even after a save.

**Render MP4** includes the current cut and audio. The original short, transcript and JPG cover stay intact. Change the cover separately with **Use frame**. For posts made from a longer source, the first preview may need to download the source and prepare the excerpt.

### Edit an existing post with a prompt

Open a saved post under **Posts** and use **Edit with a prompt**. Choose the entire post, the current page’s text, or only the shared caption. For example, ask “Shorten the paragraph on page 2 and keep the names unchanged.” **Suggest edits** uses the current text, including unsaved edits.

To expand a post, choose **Entire post** and ask “Add 4 other pages with text from the article.” Or choose **Add pages** and select a count with optional writing instructions. For new pages, Media Hub reads the saved public article again or retrieves the selected transcript excerpt. Prompt-only posts use the current draft and instructions. Check the proposed pages, deselect any you want to skip, then click **Add pages** and **Save changes**. New pages inherit the cover background and contain only body text. The limit is 20 pages total.

Review the original and proposed wording, uncheck any changes you want to skip and select **Apply**. You can **Undo prompt edit** immediately, edit further or select **Save changes** to update the existing draft. Existing page order, images, crops, credits, dates and layout stay intact. As with manual changes, choosing an image or video frame also saves the current draft.

### Carousel posts

Choose **Pages** in the composer for a single post or a carousel with 2–20 pages. Generation uses the same source for the cover and follow-up pages. **Add page** or **Duplicate** also turns an existing single-page draft into a carousel. Page 1 is the branded cover with the headline, optional body, media, credit and date. Pages 2 onward show only the paragraph on a light or dark background. Select a page to edit its text. Existing assets remain available if a page moves back to the cover. Move pages with the arrows next to **Duplicate**. The first page becomes the cover. Navigate with the arrows below the preview or swipe the image on a touchscreen.

Caption and format are shared. **Save changes** saves the full carousel. Choosing an image or a frame also saves current edits across all pages. **Download all pages** exports a ZIP with numbered JPGs in reading order and a UTF-8 caption file. For video sources, use **Render MP4** on the cover. The ZIP contains still images. The body font is DM Sans, bundled with its SIL Open Font License.

Exports are 1080 pixels wide with square, 4:5 or 9:16 framing. The renderer uses the bundled Anton font and its SIL Open Font License in `backend/app/assets/posts`. Saved covers and copy survive removal of a source, but MP4 rendering needs the original video or clip. **Posts** exports files locally. The separate **Drafts** workflow publishes finished Reel clips.

## Instagram Reels

### Save a local draft

The Drafts and Brand screens are hidden from navigation. Existing local drafts remain at `/drafts` and brand controls at `/brand`. Clip cards now lead to Posts. The draft references the local MP4 and copies the caption, falling back to the title. If there are no hashtags, Media Hub suggests up to three from the source topics or a short title. Edit the text and choose **Save changes** before switching drafts. Opening the same clip again returns its existing draft or publishing record. **Discard** keeps the video.

Drafts need no Instagram account, network connection or subscription. They live in Media Hub’s SQLite database and appear in **Drafts** on this computer. Meta’s [publishing API](https://developers.facebook.com/documentation/instagram-platform/content-publishing) has no action for saving to Instagram’s in-app Drafts folder. Its temporary upload containers expire after 24 hours.

### Connect one account for direct publishing

#### Without a Facebook Page

1. Use an Instagram Creator or Business account. In [Meta for Developers](https://developers.facebook.com/apps/), choose an app owned by a business portfolio. Under **Use cases → Manage messaging & content on Instagram → Customize**, open **API setup with Unified login**.
2. Follow [Meta’s Unified Login guide](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/get-started) to create an Instagram-compatible configuration. Include `instagram_basic` and `instagram_content_publish` and keep Meta’s required permissions. Meta lists an HTTPS redirect URL and webhook endpoint for the full login flow. This local app uses a manually generated token for your own account.
3. In **Generate access tokens**, choose **Add account**. Accept the invitation on Instagram web under **Settings → Website permissions → Apps and websites → Tester Invites**. Return to the Unified Login dashboard, select **Generate token**, sign in and copy the system-user token.
4. In Media Hub **Settings → Instagram Reels**, choose **Unified Login · No Facebook Page**. Enter your Instagram username, paste the token and click **Verify & connect**. Media Hub verifies your username against the accounts assigned to the token. If it fails, check the portfolio, Instagram access and token type. The separate Instagram Login user token uses a different API.

#### With a Facebook Page

1. Use an Instagram Business or Creator account linked to a Facebook Page you manage. Make sure you have permission to create Page content.
2. In [Meta for Developers](https://developers.facebook.com/apps/), set up the [Instagram API with Facebook Login](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-facebook-login/get-started) and Facebook Login for Business. Use your app role and your own managed assets for development. Meta may require additional permissions for assets managed through Business Manager.
3. In [Graph API Explorer](https://developers.facebook.com/tools/explorer/), select that app. Generate a user token with `pages_show_list`, `pages_read_engagement`, `instagram_basic` and `instagram_content_publish`. Grant access to the linked Page. Select **Get Page Access Token** for that Page. Alternatively query `GET /me/accounts?fields=name,access_token,instagram_business_account` with the user token and take the matching Page’s `access_token`.
4. Open **Settings → Instagram Reels** on localhost, select **Facebook Page**, paste the **Page** token, and select **Verify & connect**. Confirm the displayed @username. Verification checks the linked account without posting. Meta checks publishing permissions when you submit. Replace expired tokens here.

Keep the token private. The backend stores it unencrypted alongside the database (by default `data/mediahub.instagram.json`, owner-only permissions on Unix). Git and Media Hub ZIP backups exclude this file. **Disconnect** removes the local copy. Revoke the permission in Meta to invalidate access. Do not expose this single-user app on a public server.

### Publish a reviewed draft

Choose **Publish to Instagram**, verify the destination, then **Publish now**. Leave Media Hub and its worker running. The worker prepares a temporary MP4 with 128 kbps AAC audio, preserves the original, uploads directly to Meta, checks processing, then publishes the Reel. No publicly hosted video or tunnel is needed. Keep captions within 2,200 characters and check the [media requirements](https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media).

A failed preparation or upload leaves the draft editable. If the final result is uncertain, **Check status** queries the existing container without resending the post. The app blocks retries until Meta confirms failure or expiry. Published records are read-only. Deleting a source or clip removes its local drafts and publishing records. Existing Instagram posts remain live.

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
CLAUDE_MODEL=
WHISPER_MODEL=small
MAX_VIDEO_DURATION_MINUTES=120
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

The standard suite is offline: YouTube, both AI providers, and internet access are mocked or avoided. It covers URL rules, duration validation, transcript normalization, subtitle shifting and ASS generation, candidate limits, durable jobs and stale recovery, mock AI, malformed structured results, branding overlay, FFmpeg output, and a mock end-to-end transcript-to-MP4 workflow.

```bash
make test
```

Run the frontend subtitle-selection tests with:

```bash
cd frontend
npm test
```

The following optional checks each send one small live request with the selected CLI account.

```bash
cd backend
RUN_CODEX_INTEGRATION_TESTS=1 .venv/bin/python -m pytest tests/test_codex_integration.py
RUN_CLAUDE_INTEGRATION_TESTS=1 .venv/bin/python -m pytest tests/test_claude.py -k integration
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

Change the organization name, logo, colors, subtitle size, and subtitle position at `/brand`. Uploaded PNG, JPG, and WEBP logos are validated and stored locally. Transparent PNG is supported. Logo overlay is optional per clip.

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

### AI connections

- For Claude, check `claude --version` and `claude auth status`, then run `claude auth login` if needed.
- For Codex, run `codex --version` and `codex login status`.
- If authentication is required, run `codex login` outside Media Hub.
- Do not add `OPENAI_API_KEY`; Media Hub intentionally uses ChatGPT-authenticated local Codex.
- If the CLI moved, ensure the same terminal that starts Media Hub can find `codex` on `PATH`.
- A provider failure leaves the transcript available for manual clipping or a retry.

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
                            ├── Codex SDK or Claude CLI
                            ├── FFmpeg + ASS + logo overlay
                       └── Instagram Reel publishing (optional)
```

FastAPI handles local data, connection verification, status checks and interactive post generation and rendering. The worker runs yt-dlp, Whisper, the chosen AI provider, FFmpeg and confirmed Instagram uploads. Browser refreshes do not lose progress because job and media state is stored in SQLite.

## Current MVP limitations

- YouTube only; no arbitrary upload or other video services
- Public/unlisted videos only, without browser cookies
- One local user and one worker by default
- CPU Whisper can be slow
- Center-based framing only; no face tracking or full timeline editor
- Phrase/sentence subtitles, not word-by-word animation
- Publishing supports one connected Instagram professional account. No scheduling, analytics, user accounts, or cloud hosting.
