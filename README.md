## Application Usage

1. Launch the FastAPI application and open the dashboard in a web browser.
2. Allow microphone access.
3. Select the preferred transcription language.
4. Start recording and speak into the microphone.
5. Stop recording and review the generated transcription.
6. Save, view, edit or delete transcriptions using the history dashboard.

## Troubleshooting

- Ensure microphone permissions are enabled.
- Keep the backend server running while using the dashboard.
- Allow sufficient time for the initial Whisper model download.
- Check backend logs if transcription results are not displayed.

## Privacy

Use non-sensitive sample speech when testing the application. Local transcription databases should not be committed to the public repository.# Speech to Text — Internship Technical Task

A single-user transcription workspace using FastAPI, SQLite and self-hosted multilingual Faster Whisper. Audio is streamed over WebSocket as 16 kHz mono PCM, decoded into interim and final utterances, and saved only when requested. No API key is required.

## Run locally (Windows / VS Code)

Install Python 3.11 or 3.12, extract this ZIP and open the speechdesk folder in VS Code. In its terminal run:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://localhost:8000 in Chrome or Edge and allow microphone access. Do not open index.html directly. On Linux/macOS use `.venv/bin/python` instead. The first transcription downloads the multilingual small Whisper model (internet and several hundred MB of storage required). CPU inference may take time. To use a smaller model set `$env:WHISPER_MODEL="base"` before starting the server in PowerShell; accuracy may decrease.

## Demonstration

Choose Hindi + English, start recording and say “आज की meeting में हम project का update discuss करेंगे।” Pause briefly, stop, wait for final text, correct it if needed, enter a title and save. Search for the title, edit the record, copy/export it, read it aloud, and delete it. Reload to verify persistence. Mixed-language recognition is best effort, not guaranteed word-for-word. Browser read-aloud depends on available voices and may pronounce mixed languages imperfectly.

## Database and API

SQLite creates `transcriptions.db` automatically in the working directory. Set `DATABASE_URL` and install the corresponding SQLAlchemy driver for PostgreSQL or MySQL. API documentation: http://localhost:8000/docs. REST endpoints: GET/POST `/api/transcriptions`, GET/PUT/DELETE `/api/transcriptions/{id}`, GET `/api/health`. WebSocket: `/ws/transcribe?mode=hinglish`.

## Tests

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q
```

Tests use an isolated SQLite database and a mock speech engine. They cover CRUD, validation, search, pagination, health, streaming partial/final results, stop flushing, silence and invalid modes. Mock results are not real recognition. For a UI-only demo set `$env:ENGINE="mock"` before starting; remove that variable for real speech recognition.

## Deployment

Run the included Dockerfile on a Python-capable hosting service with persistent storage and HTTPS/WebSocket support. GitHub Pages alone cannot run this Python backend. This is a single-user assignment, not an authenticated multi-user production service; add authentication, access controls, rate limits and storage isolation before exposing sensitive recordings or transcripts publicly. Actual microphone/model accuracy and browser voice playback require local testing.
