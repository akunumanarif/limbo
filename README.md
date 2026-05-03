# Soundscape Automation Studio

Local-first MVP for producing long-form faceless soundscape videos. It includes a FastAPI backend, SQLite database, local storage, browser UI, asset upload, audio layer mixing, template metadata, quality checklist, and FFmpeg render jobs.

## Requirements

- Python 3.10+
- FFmpeg and FFprobe available in `PATH`
- Python packages: `fastapi`, `uvicorn`, `python-multipart`, `pydantic`

The current development machine already has these installed.

## Run Locally

```powershell
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open:

```text
http://127.0.0.1:8000
```

The app creates `soundscape.db` and `storage/` automatically on first start.

## Optional Environment

Copy `.env.example` values into your shell or process manager if you want custom paths.

```powershell
$env:STORAGE_DIR="./storage"
$env:DATABASE_URL="sqlite:///./soundscape.db"
$env:FFMPEG_PATH="ffmpeg"
$env:FFPROBE_PATH="ffprobe"
python -m uvicorn main:app --reload
```

## MVP Workflow

1. Create a project from the Projects dashboard.
2. Upload audio/image/video assets in Assets.
3. Add uploaded samples or procedural brown noise in the project Audio tab.
4. Generate a short preview WAV.
5. Configure dark screen, image, or video-loop visual.
6. Generate metadata using the template fallback.
7. Tick the quality checklist.
8. Render MP4 and download the video, metadata, and logs.

### Seamless Audio Loops

Short ambience samples can be smoothed from each audio layer. Enable loop smoothing, set overlap seconds, and trim any silence at the start or end of the file. The renderer builds a staggered loop bed so a 10-second rain sample can run through a longer video without an obvious gap at every repeat.

## Test Assets

Generate a 20-second brown-noise WAV and a dark JPG background:

```powershell
python .\scripts\generate_test_assets.py
```

## Storage Layout

```text
storage/
  assets/
    audio/
    images/
    videos/
  outputs/
    audio/
    metadata/
    previews/
    videos/
  work/
  logs/
```

## Notes

- AI providers and YouTube upload are intentionally disabled for MVP.
- Render cancellation marks a job cancelled, but FFmpeg process interruption is not yet implemented.
- For 8-hour videos, expect large audio intermediates and long FFmpeg runtime.
