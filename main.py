import json
import mimetypes
import os
import random
import shutil
import sqlite3
import subprocess
import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from pydantic import BaseModel, Field


load_dotenv()

APP_ENV = os.getenv("APP_ENV", "local")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./soundscape.db")
STORAGE_DIR = Path(os.getenv("STORAGE_DIR", "./storage"))
FFMPEG_PATH = os.getenv("FFMPEG_PATH", "ffmpeg")
FFPROBE_PATH = os.getenv("FFPROBE_PATH", "ffprobe")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "500"))
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8001").rstrip("/")
YOUTUBE_UPLOAD_ENABLED = os.getenv("YOUTUBE_UPLOAD_ENABLED", "false").lower() == "true"
YOUTUBE_CLIENT_SECRETS_FILE = os.getenv("YOUTUBE_CLIENT_SECRETS_FILE", "./secrets/youtube_client_secret.json")
YOUTUBE_TOKEN_FILE = os.getenv("YOUTUBE_TOKEN_FILE", "./secrets/youtube_token.json")
YOUTUBE_UPLOAD_PRIVACY_STATUS = os.getenv("YOUTUBE_UPLOAD_PRIVACY_STATUS", "private")
YOUTUBE_UPLOAD_RETRY_INTERVAL_MINUTES = int(os.getenv("YOUTUBE_UPLOAD_RETRY_INTERVAL_MINUTES", "15"))
OUTPUT_RETENTION_MINUTES = int(os.getenv("OUTPUT_RETENTION_MINUTES", "60"))
SEAMLESS_LOOP_SAMPLE_RATE = 48000
MAX_SEAMLESS_LOOP_SECONDS = 300
YOUTUBE_UPLOAD_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
SCHEDULER_STARTED = False
YOUTUBE_UPLOAD_LOCK = threading.Lock()

ROOT = Path(__file__).parent.resolve()
DB_PATH = Path(DATABASE_URL.replace("sqlite:///", "", 1))
if not DB_PATH.is_absolute():
    DB_PATH = ROOT / DB_PATH

ASSET_EXTENSIONS = {
    "audio": {".wav", ".mp3", ".flac", ".ogg"},
    "image": {".png", ".jpg", ".jpeg", ".webp"},
    "video": {".mp4", ".mov"},
}
JOB_STATUSES = {
    "queued",
    "preparing_assets",
    "mixing_audio",
    "composing_video",
    "validating_output",
    "completed",
    "failed",
    "cancelled",
}


def now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def utcnow() -> datetime:
    return datetime.utcnow()


def parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", ""))
    except ValueError:
        return None


def make_id() -> str:
    return str(uuid.uuid4())


def slugify(value: str) -> str:
    safe = "".join(c.lower() if c.isalnum() else "-" for c in value).strip("-")
    return "-".join(part for part in safe.split("-") if part)[:80] or "soundscape"


def ensure_storage() -> None:
    for rel in [
        "assets/audio",
        "assets/images",
        "assets/videos",
        "outputs/videos",
        "outputs/audio",
        "outputs/metadata",
        "outputs/previews",
        "work",
        "logs",
    ]:
        (STORAGE_DIR / rel).mkdir(parents=True, exist_ok=True)


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def json_load(value: str | None, fallback: Any) -> Any:
    if not value:
        return fallback
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return fallback


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    for key in ["visual_config", "render_config", "metadata_config", "quality_checklist", "effect_config", "config"]:
        if key in item:
            item[key] = json_load(item[key], {} if key != "quality_checklist" else [])
    return item


def run_command(args: list[str], log_file: Path | None = None) -> subprocess.CompletedProcess:
    if log_file:
        with log_file.open("a", encoding="utf-8") as handle:
            handle.write("$ " + " ".join(str(a) for a in args) + "\n")
            result = subprocess.run(args, stdout=handle, stderr=subprocess.STDOUT, text=True)
    else:
        result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode != 0:
        detail = getattr(result, "stderr", "") or f"Command failed with exit code {result.returncode}"
        raise RuntimeError(detail[-2000:])
    return result


def ffprobe_json(path: Path) -> dict[str, Any]:
    result = run_command([
        FFPROBE_PATH,
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=width,height",
        "-of",
        "json",
        str(path),
    ])
    return json.loads(result.stdout or "{}")


def media_duration(path: Path) -> float | None:
    try:
        data = ffprobe_json(path)
        duration = data.get("format", {}).get("duration")
        return float(duration) if duration else None
    except Exception:
        return None


def media_dimensions(path: Path) -> tuple[int | None, int | None]:
    try:
        data = ffprobe_json(path)
        for stream in data.get("streams", []):
            if stream.get("width") and stream.get("height"):
                return int(stream["width"]), int(stream["height"])
    except Exception:
        pass
    return None, None


def init_db() -> None:
    ensure_storage()
    with connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS projects (
              id TEXT PRIMARY KEY,
              name TEXT NOT NULL,
              slug TEXT NOT NULL,
              theme TEXT NOT NULL DEFAULT '',
              niche TEXT NOT NULL DEFAULT '',
              target_use_case TEXT NOT NULL DEFAULT 'sleep',
              language TEXT NOT NULL DEFAULT 'en',
              duration_seconds INTEGER NOT NULL DEFAULT 600,
              status TEXT NOT NULL DEFAULT 'draft',
              description TEXT NOT NULL DEFAULT '',
              visual_config TEXT NOT NULL DEFAULT '{}',
              render_config TEXT NOT NULL DEFAULT '{}',
              metadata_config TEXT NOT NULL DEFAULT '{}',
              quality_checklist TEXT NOT NULL DEFAULT '[]',
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS assets (
              id TEXT PRIMARY KEY,
              file_name TEXT NOT NULL,
              original_file_name TEXT NOT NULL,
              file_path TEXT NOT NULL,
              asset_type TEXT NOT NULL,
              mime_type TEXT NOT NULL,
              size_bytes INTEGER NOT NULL,
              duration_seconds REAL,
              width INTEGER,
              height INTEGER,
              source_note TEXT,
              license_note TEXT,
              created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audio_layers (
              id TEXT PRIMARY KEY,
              project_id TEXT NOT NULL,
              asset_id TEXT,
              layer_type TEXT NOT NULL DEFAULT 'uploaded_sample',
              name TEXT NOT NULL,
              volume_db REAL NOT NULL DEFAULT -6,
              start_offset_seconds REAL NOT NULL DEFAULT 0,
              loop_enabled INTEGER NOT NULL DEFAULT 1,
              fade_in_seconds REAL NOT NULL DEFAULT 2,
              fade_out_seconds REAL NOT NULL DEFAULT 5,
              playback_mode TEXT NOT NULL DEFAULT 'continuous',
              event_count INTEGER NOT NULL DEFAULT 3,
              event_min_gap_seconds REAL NOT NULL DEFAULT 300,
              event_start_after_seconds REAL NOT NULL DEFAULT 0,
              event_end_before_seconds REAL NOT NULL DEFAULT 0,
              loop_smoothing_enabled INTEGER NOT NULL DEFAULT 1,
              loop_crossfade_seconds REAL NOT NULL DEFAULT 2,
              trim_start_seconds REAL NOT NULL DEFAULT 0,
              trim_end_seconds REAL NOT NULL DEFAULT 0,
              random_start_enabled INTEGER NOT NULL DEFAULT 0,
              random_volume_min_db REAL,
              random_volume_max_db REAL,
              pan REAL,
              effect_config TEXT NOT NULL DEFAULT '{}',
              sort_order INTEGER NOT NULL DEFAULT 0,
              is_muted INTEGER NOT NULL DEFAULT 0,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS presets (
              id TEXT PRIMARY KEY,
              name TEXT NOT NULL,
              description TEXT NOT NULL DEFAULT '',
              config TEXT NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS render_jobs (
              id TEXT PRIMARY KEY,
              project_id TEXT NOT NULL,
              status TEXT NOT NULL DEFAULT 'queued',
              progress_percent INTEGER NOT NULL DEFAULT 0,
              current_step TEXT NOT NULL DEFAULT 'Queued',
              error_message TEXT,
              log_path TEXT,
              output_video_path TEXT,
              output_audio_path TEXT,
              metadata_export_path TEXT,
              output_cleaned_at TEXT,
              youtube_upload_status TEXT NOT NULL DEFAULT 'pending',
              youtube_upload_error TEXT,
              youtube_video_id TEXT,
              youtube_uploaded_at TEXT,
              youtube_retry_count INTEGER NOT NULL DEFAULT 0,
              youtube_next_retry_at TEXT,
              started_at TEXT,
              completed_at TEXT,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );
            """
        )
        ensure_column(conn, "audio_layers", "playback_mode", "TEXT NOT NULL DEFAULT 'continuous'")
        ensure_column(conn, "audio_layers", "event_count", "INTEGER NOT NULL DEFAULT 3")
        ensure_column(conn, "audio_layers", "event_min_gap_seconds", "REAL NOT NULL DEFAULT 300")
        ensure_column(conn, "audio_layers", "event_start_after_seconds", "REAL NOT NULL DEFAULT 0")
        ensure_column(conn, "audio_layers", "event_end_before_seconds", "REAL NOT NULL DEFAULT 0")
        ensure_column(conn, "audio_layers", "loop_smoothing_enabled", "INTEGER NOT NULL DEFAULT 1")
        ensure_column(conn, "audio_layers", "loop_crossfade_seconds", "REAL NOT NULL DEFAULT 2")
        ensure_column(conn, "audio_layers", "trim_start_seconds", "REAL NOT NULL DEFAULT 0")
        ensure_column(conn, "audio_layers", "trim_end_seconds", "REAL NOT NULL DEFAULT 0")
        ensure_column(conn, "render_jobs", "output_cleaned_at", "TEXT")
        ensure_column(conn, "render_jobs", "youtube_upload_status", "TEXT NOT NULL DEFAULT 'pending'")
        ensure_column(conn, "render_jobs", "youtube_upload_error", "TEXT")
        ensure_column(conn, "render_jobs", "youtube_video_id", "TEXT")
        ensure_column(conn, "render_jobs", "youtube_uploaded_at", "TEXT")
        ensure_column(conn, "render_jobs", "youtube_retry_count", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(conn, "render_jobs", "youtube_next_retry_at", "TEXT")


def ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1)
    theme: str = ""
    niche: str = "sleep soundscape"
    target_use_case: str = "sleep"
    language: str = "en"
    duration_seconds: int = Field(default=600, ge=10, le=28800)


class ProjectPatch(BaseModel):
    name: str | None = None
    theme: str | None = None
    niche: str | None = None
    target_use_case: str | None = None
    language: str | None = None
    duration_seconds: int | None = Field(default=None, ge=10, le=28800)
    description: str | None = None
    visual_config: dict[str, Any] | None = None
    render_config: dict[str, Any] | None = None
    metadata_config: dict[str, Any] | None = None
    quality_checklist: list[str] | None = None
    status: str | None = None


class AudioLayerCreate(BaseModel):
    asset_id: str | None = None
    layer_type: str = "uploaded_sample"
    name: str = "New layer"
    volume_db: float = -6
    start_offset_seconds: float = 0
    loop_enabled: bool = True
    fade_in_seconds: float = 2
    fade_out_seconds: float = 5
    playback_mode: str = "continuous"
    event_count: int = Field(default=3, ge=0, le=100)
    event_min_gap_seconds: float = Field(default=300, ge=0, le=28800)
    event_start_after_seconds: float = Field(default=0, ge=0, le=28800)
    event_end_before_seconds: float = Field(default=0, ge=0, le=28800)
    loop_smoothing_enabled: bool = True
    loop_crossfade_seconds: float = Field(default=2, ge=0, le=30)
    trim_start_seconds: float = Field(default=0, ge=0, le=300)
    trim_end_seconds: float = Field(default=0, ge=0, le=300)
    random_start_enabled: bool = False
    random_volume_min_db: float | None = None
    random_volume_max_db: float | None = None
    pan: float | None = None
    effect_config: dict[str, Any] = Field(default_factory=dict)


class AudioLayerPatch(AudioLayerCreate):
    name: str | None = None
    layer_type: str | None = None
    loop_enabled: bool | None = None
    is_muted: bool | None = None


class ReorderRequest(BaseModel):
    layer_ids: list[str]


class PreviewRequest(BaseModel):
    preview_seconds: int = Field(default=60, ge=5, le=300)


class MetadataRequest(BaseModel):
    provider: str = "template"
    audience: str = "global sleep audience"
    tone: str = "calm SEO-friendly"


class RenderRequest(BaseModel):
    confirm_quality_checklist: bool = False


class PresetCreate(BaseModel):
    name: str
    description: str = ""
    project_id: str | None = None
    config: dict[str, Any] | None = None


app = FastAPI(title="Soundscape Automation Studio", version="0.1.0")
ensure_storage()


@app.on_event("startup")
def startup() -> None:
    init_db()
    start_schedulers()


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
app.mount("/storage", StaticFiles(directory=STORAGE_DIR), name="storage")


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (ROOT / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "env": APP_ENV, "storage_dir": str(STORAGE_DIR), "ffmpeg": FFMPEG_PATH}


@app.get("/api/projects")
def list_projects(q: str = "", status: str = "") -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if q:
        clauses.append("(name LIKE ? OR theme LIKE ?)")
        params.extend([f"%{q}%", f"%{q}%"])
    if status:
        clauses.append("status = ?")
        params.append(status)
    where = "WHERE " + " AND ".join(clauses) if clauses else ""
    with connect() as conn:
        rows = conn.execute(f"SELECT * FROM projects {where} ORDER BY updated_at DESC", params).fetchall()
    return [row_to_dict(row) for row in rows]


@app.post("/api/projects")
def create_project(payload: ProjectCreate) -> dict[str, Any]:
    project_id = make_id()
    created = now()
    visual = {"mode": "dark", "asset_id": None, "slow_zoom": False, "resolution": "1920x1080"}
    render = {"fps": 24, "audio_bitrate": "192k", "video_preset": "veryfast"}
    checklist = []
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO projects
            (id, name, slug, theme, niche, target_use_case, language, duration_seconds, visual_config, render_config, quality_checklist, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                payload.name,
                slugify(payload.name),
                payload.theme,
                payload.niche,
                payload.target_use_case,
                payload.language,
                payload.duration_seconds,
                json.dumps(visual),
                json.dumps(render),
                json.dumps(checklist),
                created,
                created,
            ),
        )
    return get_project(project_id)


@app.get("/api/projects/{project_id}")
def get_project(project_id: str) -> dict[str, Any]:
    with connect() as conn:
        project = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not project:
            raise HTTPException(404, "Project not found")
        layers = conn.execute(
            """
            SELECT audio_layers.*, assets.file_name AS asset_file_name, assets.asset_type AS asset_type
            FROM audio_layers
            LEFT JOIN assets ON assets.id = audio_layers.asset_id
            WHERE project_id = ?
            ORDER BY sort_order ASC, created_at ASC
            """,
            (project_id,),
        ).fetchall()
        latest_job = conn.execute(
            "SELECT * FROM render_jobs WHERE project_id = ? ORDER BY created_at DESC LIMIT 1",
            (project_id,),
        ).fetchone()
    data = row_to_dict(project)
    data["audio_layers"] = [row_to_dict(row) for row in layers]
    data["latest_render_job"] = row_to_dict(latest_job) if latest_job else None
    return data


@app.patch("/api/projects/{project_id}")
def update_project(project_id: str, payload: ProjectPatch) -> dict[str, Any]:
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        return get_project(project_id)
    assignments = []
    params: list[Any] = []
    for key, value in fields.items():
        if key in {"visual_config", "render_config", "metadata_config", "quality_checklist"}:
            value = json.dumps(value)
        assignments.append(f"{key} = ?")
        params.append(value)
    assignments.append("updated_at = ?")
    params.append(now())
    params.append(project_id)
    with connect() as conn:
        conn.execute(f"UPDATE projects SET {', '.join(assignments)} WHERE id = ?", params)
    return get_project(project_id)


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: str) -> dict[str, bool]:
    with connect() as conn:
        conn.execute("DELETE FROM audio_layers WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM render_jobs WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    return {"ok": True}


@app.post("/api/projects/{project_id}/duplicate")
def duplicate_project(project_id: str) -> dict[str, Any]:
    original = get_project(project_id)
    new_id = make_id()
    created = now()
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO projects
            (id, name, slug, theme, niche, target_use_case, language, duration_seconds, status, description,
             visual_config, render_config, metadata_config, quality_checklist, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id,
                original["name"] + " Copy",
                slugify(original["name"] + " Copy"),
                original["theme"],
                original["niche"],
                original["target_use_case"],
                original["language"],
                original["duration_seconds"],
                original["description"],
                json.dumps(original["visual_config"]),
                json.dumps(original["render_config"]),
                json.dumps(original["metadata_config"]),
                json.dumps(original["quality_checklist"]),
                created,
                created,
            ),
        )
        for idx, layer in enumerate(original["audio_layers"]):
            conn.execute(
                """
                INSERT INTO audio_layers
                (id, project_id, asset_id, layer_type, name, volume_db, start_offset_seconds, loop_enabled,
                 fade_in_seconds, fade_out_seconds, playback_mode, event_count, event_min_gap_seconds,
                 event_start_after_seconds, event_end_before_seconds, loop_smoothing_enabled, loop_crossfade_seconds,
                 trim_start_seconds, trim_end_seconds, random_start_enabled, random_volume_min_db, random_volume_max_db,
                 pan, effect_config, sort_order, is_muted, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    make_id(),
                    new_id,
                    layer["asset_id"],
                    layer["layer_type"],
                    layer["name"],
                    layer["volume_db"],
                    layer["start_offset_seconds"],
                    layer["loop_enabled"],
                    layer["fade_in_seconds"],
                    layer["fade_out_seconds"],
                    layer.get("playback_mode", "continuous"),
                    layer.get("event_count", 3),
                    layer.get("event_min_gap_seconds", 300),
                    layer.get("event_start_after_seconds", 0),
                    layer.get("event_end_before_seconds", 0),
                    layer.get("loop_smoothing_enabled", 1),
                    layer.get("loop_crossfade_seconds", 2),
                    layer.get("trim_start_seconds", 0),
                    layer.get("trim_end_seconds", 0),
                    layer["random_start_enabled"],
                    layer["random_volume_min_db"],
                    layer["random_volume_max_db"],
                    layer["pan"],
                    json.dumps(layer["effect_config"]),
                    idx,
                    layer["is_muted"],
                    created,
                    created,
                ),
            )
    return get_project(new_id)


def classify_asset(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    for asset_type, extensions in ASSET_EXTENSIONS.items():
        if ext in extensions:
            return asset_type
    raise HTTPException(400, {"error": {"code": "INVALID_FILE_TYPE", "message": f"Unsupported file extension: {ext}"}})


@app.get("/api/assets")
def list_assets(asset_type: str = "") -> list[dict[str, Any]]:
    with connect() as conn:
        if asset_type:
            rows = conn.execute("SELECT * FROM assets WHERE asset_type = ? ORDER BY created_at DESC", (asset_type,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM assets ORDER BY created_at DESC").fetchall()
    return [row_to_dict(row) for row in rows]


@app.post("/api/assets/upload")
def upload_asset(
    file: UploadFile = File(...),
    source_note: str = Form(""),
    license_note: str = Form(""),
) -> dict[str, Any]:
    asset_type = classify_asset(file.filename or "")
    ext = Path(file.filename or "").suffix.lower()
    asset_id = make_id()
    clean_name = slugify(Path(file.filename or "asset").stem)
    file_name = f"{clean_name}-{asset_id[:8]}{ext}"
    target_dir = STORAGE_DIR / "assets" / (asset_type + "s" if asset_type != "audio" else "audio")
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / file_name
    size = 0
    with target.open("wb") as handle:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_UPLOAD_MB * 1024 * 1024:
                target.unlink(missing_ok=True)
                raise HTTPException(413, f"File exceeds {MAX_UPLOAD_MB} MB")
            handle.write(chunk)
    duration = media_duration(target) if asset_type in {"audio", "video"} else None
    width, height = media_dimensions(target) if asset_type in {"image", "video"} else (None, None)
    mime_type = file.content_type or mimetypes.guess_type(file_name)[0] or "application/octet-stream"
    created = now()
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO assets
            (id, file_name, original_file_name, file_path, asset_type, mime_type, size_bytes, duration_seconds, width, height,
             source_note, license_note, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (asset_id, file_name, file.filename, str(target), asset_type, mime_type, size, duration, width, height, source_note, license_note, created),
        )
    return get_asset(asset_id)


@app.get("/api/assets/{asset_id}")
def get_asset(asset_id: str) -> dict[str, Any]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Asset not found")
    return row_to_dict(row)


@app.get("/api/assets/{asset_id}/file")
def asset_file(asset_id: str) -> FileResponse:
    asset = get_asset(asset_id)
    return FileResponse(asset["file_path"], media_type=asset["mime_type"], filename=asset["original_file_name"])


@app.delete("/api/assets/{asset_id}")
def delete_asset(asset_id: str) -> dict[str, bool]:
    with connect() as conn:
        used = conn.execute("SELECT COUNT(*) AS count FROM audio_layers WHERE asset_id = ?", (asset_id,)).fetchone()["count"]
        visual_used = conn.execute("SELECT COUNT(*) AS count FROM projects WHERE visual_config LIKE ?", (f"%{asset_id}%",)).fetchone()["count"]
        if used or visual_used:
            raise HTTPException(409, "Asset is used by a project")
        asset = conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
        if asset:
            Path(asset["file_path"]).unlink(missing_ok=True)
        conn.execute("DELETE FROM assets WHERE id = ?", (asset_id,))
    return {"ok": True}


@app.post("/api/projects/{project_id}/audio-layers")
def create_audio_layer(project_id: str, payload: AudioLayerCreate) -> dict[str, Any]:
    get_project(project_id)
    layer_id = make_id()
    created = now()
    with connect() as conn:
        order = conn.execute("SELECT COALESCE(MAX(sort_order), -1) + 1 AS next FROM audio_layers WHERE project_id = ?", (project_id,)).fetchone()["next"]
        conn.execute(
            """
            INSERT INTO audio_layers
            (id, project_id, asset_id, layer_type, name, volume_db, start_offset_seconds, loop_enabled, fade_in_seconds,
             fade_out_seconds, playback_mode, event_count, event_min_gap_seconds, event_start_after_seconds,
             event_end_before_seconds, loop_smoothing_enabled, loop_crossfade_seconds, trim_start_seconds,
             trim_end_seconds, random_start_enabled, random_volume_min_db, random_volume_max_db, pan, effect_config,
             sort_order, is_muted, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (
                layer_id,
                project_id,
                payload.asset_id,
                payload.layer_type,
                payload.name,
                payload.volume_db,
                payload.start_offset_seconds,
                int(payload.loop_enabled),
                payload.fade_in_seconds,
                payload.fade_out_seconds,
                payload.playback_mode,
                payload.event_count,
                payload.event_min_gap_seconds,
                payload.event_start_after_seconds,
                payload.event_end_before_seconds,
                int(payload.loop_smoothing_enabled),
                payload.loop_crossfade_seconds,
                payload.trim_start_seconds,
                payload.trim_end_seconds,
                int(payload.random_start_enabled),
                payload.random_volume_min_db,
                payload.random_volume_max_db,
                payload.pan,
                json.dumps(payload.effect_config),
                order,
                created,
                created,
            ),
        )
    return get_project(project_id)


@app.patch("/api/audio-layers/{layer_id}")
def update_audio_layer(layer_id: str, payload: AudioLayerPatch) -> dict[str, Any]:
    fields = payload.model_dump(exclude_unset=True)
    with connect() as conn:
        row = conn.execute("SELECT project_id FROM audio_layers WHERE id = ?", (layer_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Audio layer not found")
        assignments = []
        params: list[Any] = []
        for key, value in fields.items():
            if key == "effect_config":
                value = json.dumps(value)
            if isinstance(value, bool):
                value = int(value)
            assignments.append(f"{key} = ?")
            params.append(value)
        if assignments:
            assignments.append("updated_at = ?")
            params.append(now())
            params.append(layer_id)
            conn.execute(f"UPDATE audio_layers SET {', '.join(assignments)} WHERE id = ?", params)
    return get_project(row["project_id"])


@app.delete("/api/audio-layers/{layer_id}")
def delete_audio_layer(layer_id: str) -> dict[str, bool]:
    with connect() as conn:
        conn.execute("DELETE FROM audio_layers WHERE id = ?", (layer_id,))
    return {"ok": True}


@app.post("/api/projects/{project_id}/audio-layers/reorder")
def reorder_audio_layers(project_id: str, payload: ReorderRequest) -> dict[str, Any]:
    with connect() as conn:
        for idx, layer_id in enumerate(payload.layer_ids):
            conn.execute("UPDATE audio_layers SET sort_order = ?, updated_at = ? WHERE id = ? AND project_id = ?", (idx, now(), layer_id, project_id))
    return get_project(project_id)


def project_layers(project_id: str) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT audio_layers.*, assets.file_path, assets.asset_type, assets.duration_seconds AS asset_duration_seconds
            FROM audio_layers
            LEFT JOIN assets ON assets.id = audio_layers.asset_id
            WHERE project_id = ? AND is_muted = 0
            ORDER BY sort_order ASC
            """,
            (project_id,),
        ).fetchall()
    return [row_to_dict(row) for row in rows]


def clamp_float(value: Any, default: float, minimum: float = 0, maximum: float | None = None) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = default
    number = max(minimum, number)
    if maximum is not None:
        number = min(maximum, number)
    return number


def event_start_times(project: dict[str, Any], layer: dict[str, Any], duration: int, event_duration: float) -> list[float]:
    requested_count = max(1, int(layer.get("event_count") or 1))
    min_gap = clamp_float(layer.get("event_min_gap_seconds"), 0)
    active_start = clamp_float(layer.get("event_start_after_seconds"), 0, 0, duration)
    active_end = duration - clamp_float(layer.get("event_end_before_seconds"), 0, 0, duration)
    latest_start = max(active_start, active_end - max(0, event_duration))
    span = max(0, latest_start - active_start)
    if span <= 0:
        return [active_start]
    if min_gap > 0:
        requested_count = min(requested_count, int(span // min_gap) + 1)
    seed = f"{project['id']}:{layer['id']}:{duration}:{requested_count}:{min_gap}:{active_start}:{active_end}"
    rng = random.Random(seed)
    if requested_count == 1:
        return [rng.uniform(active_start, latest_start)]
    slot_size = span / requested_count
    starts = []
    for idx in range(requested_count):
        slot_start = active_start + idx * slot_size
        slot_end = min(latest_start, slot_start + slot_size)
        starts.append(rng.uniform(slot_start, slot_end))
    return sorted(starts)


def timestamp_text(seconds: float) -> str:
    total = max(0, int(seconds))
    hours = total // 3600
    minutes = (total % 3600) // 60
    secs = total % 60
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def sparse_event_filter(project: dict[str, Any], layer: dict[str, Any], input_index: int, duration: int, label: str, log_file: Path | None) -> str:
    trim_start = clamp_float(layer.get("trim_start_seconds"), 0)
    trim_end = clamp_float(layer.get("trim_end_seconds"), 0)
    asset_duration = clamp_float(layer.get("asset_duration_seconds"), 0)
    effective_duration = max(0.1, asset_duration - trim_start - trim_end)
    trim_end_part = f":end={asset_duration - trim_end}" if trim_end and asset_duration > trim_end else ""
    starts = event_start_times(project, layer, duration, effective_duration)
    append_log(log_file, f"{layer['name']} sparse events: {', '.join(timestamp_text(start) for start in starts)}")
    base_filter = (
        f"atrim=start={trim_start}{trim_end_part},asetpts=PTS-STARTPTS,"
        f"aformat=sample_fmts=fltp:sample_rates={SEAMLESS_LOOP_SAMPLE_RATE}:channel_layouts=stereo"
    )
    if len(starts) == 1:
        delay_ms = int(starts[0] * 1000)
        return f"[{input_index}:a]{base_filter},adelay={delay_ms}:all=1[{label}src]"
    split_labels = "".join(f"[{label}eventraw{idx}]" for idx in range(len(starts)))
    parts = [f"[{input_index}:a]{base_filter},asplit={len(starts)}{split_labels}"]
    mix_labels = []
    for idx, start in enumerate(starts):
        event_label = f"{label}event{idx}"
        delay_ms = int(start * 1000)
        parts.append(f"[{label}eventraw{idx}]adelay={delay_ms}:all=1[{event_label}]")
        mix_labels.append(f"[{event_label}]")
    parts.append(f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=longest:normalize=0[{label}src]")
    return ";".join(parts)


def layer_source_filter(layer: dict[str, Any], input_index: int, duration: int, label: str) -> str:
    trim_start = clamp_float(layer.get("trim_start_seconds"), 0)
    trim_end = clamp_float(layer.get("trim_end_seconds"), 0)
    asset_duration = clamp_float(layer.get("asset_duration_seconds"), 0)
    effective_duration = max(0, asset_duration - trim_start - trim_end)
    smoothing_enabled = bool(layer.get("loop_smoothing_enabled", 1))
    loop_enabled = bool(layer.get("loop_enabled", 1))

    if smoothing_enabled and loop_enabled and 1 <= effective_duration <= MAX_SEAMLESS_LOOP_SECONDS:
        loop_samples = max(1, int(effective_duration * SEAMLESS_LOOP_SAMPLE_RATE))
        overlap_seconds = min(effective_duration / 2, max(0.1, clamp_float(layer.get("loop_crossfade_seconds"), 2, 0, effective_duration / 2)))
        offset_seconds = max(0, effective_duration - overlap_seconds)
        offset_ms = int(offset_seconds * 1000)
        trim_end_part = f":end={asset_duration - trim_end}" if trim_end and asset_duration > trim_end else ""
        return (
            f"[{input_index}:a]aresample={SEAMLESS_LOOP_SAMPLE_RATE},aformat=sample_fmts=fltp:sample_rates={SEAMLESS_LOOP_SAMPLE_RATE}:channel_layouts=stereo,"
            f"atrim=start={trim_start}{trim_end_part},asetpts=PTS-STARTPTS,asplit=2[{label}raw0][{label}raw1];"
            f"[{label}raw0]aloop=loop=-1:size={loop_samples},atrim=0:{duration},asetpts=PTS-STARTPTS[{label}loop0];"
            f"[{label}raw1]aloop=loop=-1:size={loop_samples},atrim=0:{duration},asetpts=PTS-STARTPTS,adelay={offset_ms}:all=1,volume=-9dB[{label}loop1];"
            f"[{label}loop0][{label}loop1]amix=inputs=2:duration=first:normalize=0[{label}src]"
        )

    source = f"[{input_index}:a]"
    filters = []
    if trim_start or trim_end:
        trim_end_part = f":end={asset_duration - trim_end}" if trim_end and asset_duration > trim_end else ""
        filters.append(f"atrim=start={trim_start}{trim_end_part}")
    if not loop_enabled:
        filters.append(f"apad=whole_dur={duration}")
    filters.extend(["asetpts=PTS-STARTPTS", f"atrim=0:{duration}", f"aformat=sample_fmts=fltp:sample_rates={SEAMLESS_LOOP_SAMPLE_RATE}:channel_layouts=stereo"])
    return f"{source}{','.join(filters)}[{label}src]"


def build_mix(project: dict[str, Any], output_path: Path, duration: int, log_file: Path | None = None) -> None:
    layers = project_layers(project["id"])
    if not layers:
        raise RuntimeError("Add at least one audio layer before rendering.")
    args = [FFMPEG_PATH, "-y"]
    filters = []
    labels = []
    input_index = 0
    for idx, layer in enumerate(layers):
        label = f"a{idx}"
        volume = layer["volume_db"]
        if layer["random_volume_min_db"] is not None and layer["random_volume_max_db"] is not None:
            volume = (float(layer["random_volume_min_db"]) + float(layer["random_volume_max_db"])) / 2
        fade_out_start = max(0, duration - float(layer["fade_out_seconds"] or 0))
        if layer["layer_type"] == "procedural_noise":
            effect_config = layer["effect_config"] if isinstance(layer["effect_config"], dict) else json_load(layer["effect_config"], {})
            color = effect_config.get("noise_color", "brown")
            args.extend(["-f", "lavfi", "-t", str(duration), "-i", f"anoisesrc=color={color}:sample_rate=48000:amplitude=0.35"])
            filters.append(f"[{input_index}:a]atrim=0:{duration},asetpts=PTS-STARTPTS,aformat=sample_fmts=fltp:sample_rates={SEAMLESS_LOOP_SAMPLE_RATE}:channel_layouts=stereo[{label}src]")
        else:
            if not layer.get("file_path"):
                raise RuntimeError(f"Layer '{layer['name']}' is missing an asset.")
            playback_mode = layer.get("playback_mode", "continuous")
            if playback_mode == "sparse":
                args.extend(["-i", layer["file_path"]])
                filters.append(sparse_event_filter(project, layer, input_index, duration, label, log_file))
            elif layer.get("loop_enabled", 1):
                args.extend(["-stream_loop", "-1", "-i", layer["file_path"]])
                filters.append(layer_source_filter(layer, input_index, duration, label))
            else:
                args.extend(["-i", layer["file_path"]])
                filters.append(layer_source_filter(layer, input_index, duration, label))
        filters.append(
            f"[{label}src]"
            f"adelay={int(float(layer['start_offset_seconds'] or 0) * 1000)}:all=1,"
            f"volume={volume}dB,afade=t=in:st=0:d={float(layer['fade_in_seconds'] or 0)},"
            f"afade=t=out:st={fade_out_start}:d={float(layer['fade_out_seconds'] or 0)},"
            f"aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[{label}]"
        )
        labels.append(f"[{label}]")
        input_index += 1
    filters.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:normalize=0,alimiter=limit=0.95,atrim=0:{duration}[mix]")
    args.extend(["-filter_complex", ";".join(filters), "-map", "[mix]", "-c:a", "pcm_s16le", str(output_path)])
    run_command(args, log_file)


@app.post("/api/projects/{project_id}/preview-audio")
def preview_audio(project_id: str, payload: PreviewRequest) -> dict[str, str]:
    project = get_project(project_id)
    output = STORAGE_DIR / "outputs" / "previews" / f"{project['slug']}-{project_id[:8]}-preview.wav"
    build_mix(project, output, payload.preview_seconds)
    return {"preview_url": f"/storage/outputs/previews/{output.name}"}


def template_metadata(project: dict[str, Any], request: MetadataRequest) -> dict[str, Any]:
    theme = project["theme"] or project["name"]
    use_case = project["target_use_case"]
    hours = round(project["duration_seconds"] / 3600, 1)
    minutes = project["duration_seconds"] // 60
    duration_text = f"{int(hours)} Hours" if hours >= 1 and hours.is_integer() else (f"{hours} Hours" if hours >= 1 else f"{minutes} Minutes")
    safe_theme = theme.replace("recorded in", "inspired by")
    titles = [
        f"{safe_theme.title()} - {duration_text} for Deep {use_case.title()}",
        f"{project['name']} - Calm Ambience for {use_case.title()}",
        f"{safe_theme.title()} Sounds - {duration_text} Dark Screen Ambience",
        f"{project['niche'].title()} - {safe_theme.title()} for Sleep, Relax, Focus",
        f"{safe_theme.title()} with Layered Natural Noise - {duration_text}",
    ]
    tags = [
        "soundscape",
        "sleep sounds",
        "ambience",
        use_case,
        project["niche"],
        safe_theme,
        "white noise",
        "brown noise",
        "relaxing sounds",
    ]
    hashtags = ["#SleepSounds", "#Ambience", "#Soundscape", f"#{use_case.title()}"]
    description = (
        f"Relax with {safe_theme}, a layered soundscape designed for {use_case}, focus, meditation, and quiet background listening.\n\n"
        "Production note: this ambience is assembled from user-provided or procedural layers in Soundscape Automation Studio. "
        "Review asset source and license notes before publishing.\n\n"
        f"Audience: {request.audience}\nTone: {request.tone}"
    )
    return {
        "title_options": titles,
        "selected_title": titles[0],
        "description": description,
        "tags": tags,
        "hashtags": hashtags,
        "thumbnail_text_options": [safe_theme.title(), f"{duration_text} Ambience", f"Deep {use_case.title()}"],
        "thumbnail_prompt": f"cinematic calm background for {safe_theme}, moody natural ambience, YouTube thumbnail, readable negative space",
    }


@app.post("/api/projects/{project_id}/generate-metadata")
def generate_metadata(project_id: str, payload: MetadataRequest) -> dict[str, Any]:
    project = get_project(project_id)
    metadata = template_metadata(project, payload)
    update_project(project_id, ProjectPatch(metadata_config=metadata))
    return metadata


@app.patch("/api/projects/{project_id}/metadata")
def save_metadata(project_id: str, metadata: dict[str, Any]) -> dict[str, Any]:
    return update_project(project_id, ProjectPatch(metadata_config=metadata))


def write_metadata_exports(project: dict[str, Any], job_id: str) -> Path:
    metadata = project.get("metadata_config") or template_metadata(project, MetadataRequest())
    base = f"{project['slug']}-{job_id[:8]}"
    json_path = STORAGE_DIR / "outputs" / "metadata" / f"{base}.json"
    txt_path = STORAGE_DIR / "outputs" / "metadata" / f"{base}.txt"
    json_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    txt_path.write_text(
        "\n".join(
            [
                f"Title: {metadata.get('selected_title', '')}",
                "",
                "Description:",
                metadata.get("description", ""),
                "",
                "Tags:",
                ", ".join(metadata.get("tags", [])),
                "",
                "Hashtags:",
                " ".join(metadata.get("hashtags", [])),
                "",
                f"Thumbnail prompt: {metadata.get('thumbnail_prompt', '')}",
            ]
        ),
        encoding="utf-8",
    )
    return txt_path


def update_job(job_id: str, **fields: Any) -> None:
    fields["updated_at"] = now()
    assignments = ", ".join(f"{key} = ?" for key in fields)
    with connect() as conn:
        conn.execute(f"UPDATE render_jobs SET {assignments} WHERE id = ?", [*fields.values(), job_id])


def append_log(log_file: Path | None, message: str) -> None:
    if not log_file:
        return
    with log_file.open("a", encoding="utf-8") as handle:
        handle.write(message.rstrip() + "\n")


def youtube_metadata(project: dict[str, Any]) -> dict[str, Any]:
    metadata = project.get("metadata_config") or template_metadata(project, MetadataRequest())
    title = metadata.get("selected_title") or project.get("name") or "Soundscape Ambience"
    description = metadata.get("description") or project.get("description") or project.get("theme") or ""
    tags = metadata.get("tags") or []
    return {
        "title": str(title)[:100],
        "description": str(description)[:5000],
        "tags": [str(tag)[:500] for tag in tags][:500],
    }


def youtube_service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    token_path = Path(YOUTUBE_TOKEN_FILE)
    if not token_path.exists():
        raise RuntimeError(f"YouTube token file not found: {token_path}")
    credentials = Credentials.from_authorized_user_file(str(token_path), YOUTUBE_UPLOAD_SCOPES)
    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
        token_path.write_text(credentials.to_json(), encoding="utf-8")
    if not credentials.valid:
        raise RuntimeError("YouTube OAuth token is invalid. Regenerate youtube_token.json.")
    return build("youtube", "v3", credentials=credentials)


def upload_video_to_youtube(project: dict[str, Any], video_path: Path, log_file: Path | None = None) -> str:
    from googleapiclient.http import MediaFileUpload

    if not YOUTUBE_UPLOAD_ENABLED:
        raise RuntimeError("YouTube upload is disabled.")
    if not Path(YOUTUBE_CLIENT_SECRETS_FILE).exists():
        raise RuntimeError(f"YouTube client secret file not found: {YOUTUBE_CLIENT_SECRETS_FILE}")
    if not video_path.exists():
        raise RuntimeError(f"Output video is no longer available: {video_path}")

    meta = youtube_metadata(project)
    body = {
        "snippet": {
            "title": meta["title"],
            "description": meta["description"],
            "tags": meta["tags"],
            "categoryId": "10",
        },
        "status": {
            "privacyStatus": YOUTUBE_UPLOAD_PRIVACY_STATUS,
            "selfDeclaredMadeForKids": False,
        },
    }
    append_log(log_file, f"Uploading to YouTube as {YOUTUBE_UPLOAD_PRIVACY_STATUS}: {meta['title']}")
    request = youtube_service().videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(str(video_path), chunksize=8 * 1024 * 1024, resumable=True),
    )
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            append_log(log_file, f"YouTube upload progress: {int(status.progress() * 100)}%")
    video_id = response.get("id")
    if not video_id:
        raise RuntimeError(f"YouTube upload did not return a video id: {response}")
    append_log(log_file, f"YouTube upload completed: https://www.youtube.com/watch?v={video_id}")
    return video_id


def upload_render_job(job_id: str) -> None:
    with YOUTUBE_UPLOAD_LOCK:
        job = get_render_job(job_id)
        if job.get("status") != "completed":
            return
        if job.get("youtube_upload_status") == "uploaded":
            return
        log_file = Path(job["log_path"]) if job.get("log_path") else None
        if not YOUTUBE_UPLOAD_ENABLED:
            update_job(job_id, youtube_upload_status="disabled", youtube_upload_error=None)
            append_log(log_file, "YouTube upload skipped because YOUTUBE_UPLOAD_ENABLED=false.")
            return
        video_path = Path(job["output_video_path"]) if job.get("output_video_path") else None
        if not video_path or not video_path.exists():
            update_job(job_id, youtube_upload_status="failed", youtube_upload_error="Output video is no longer available for upload.")
            return
        try:
            update_job(job_id, youtube_upload_status="uploading", youtube_upload_error=None)
            project = get_project(job["project_id"])
            video_id = upload_video_to_youtube(project, video_path, log_file)
            update_job(
                job_id,
                youtube_upload_status="uploaded",
                youtube_upload_error=None,
                youtube_video_id=video_id,
                youtube_uploaded_at=now(),
                youtube_next_retry_at=None,
            )
        except Exception as exc:
            retry_at = utcnow() + timedelta(minutes=YOUTUBE_UPLOAD_RETRY_INTERVAL_MINUTES)
            update_job(
                job_id,
                youtube_upload_status="failed",
                youtube_upload_error=str(exc),
                youtube_retry_count=int(job.get("youtube_retry_count") or 0) + 1,
                youtube_next_retry_at=retry_at.isoformat(timespec="seconds") + "Z",
            )
            append_log(log_file, f"YouTube upload failed: {exc}")


def retry_failed_youtube_uploads() -> None:
    due = now()
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id FROM render_jobs
            WHERE status = 'completed'
              AND youtube_upload_status = 'failed'
              AND output_video_path IS NOT NULL
              AND output_cleaned_at IS NULL
              AND (youtube_next_retry_at IS NULL OR youtube_next_retry_at <= ?)
            ORDER BY updated_at ASC
            """,
            (due,),
        ).fetchall()
    for row in rows:
        upload_render_job(row["id"])


def cleanup_expired_outputs() -> None:
    cutoff = utcnow() - timedelta(minutes=OUTPUT_RETENTION_MINUTES)
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM render_jobs
            WHERE status = 'completed'
              AND completed_at IS NOT NULL
              AND output_cleaned_at IS NULL
            """
        ).fetchall()
    for row in rows:
        job = row_to_dict(row)
        completed_at = parse_timestamp(job.get("completed_at"))
        if not completed_at or completed_at > cutoff:
            continue
        for key in ["output_video_path", "output_audio_path", "metadata_export_path"]:
            path_value = job.get(key)
            if path_value:
                Path(path_value).unlink(missing_ok=True)
        update_job(job["id"], output_video_path=None, output_audio_path=None, metadata_export_path=None, output_cleaned_at=now())


def scheduler_loop(interval_seconds: int, action) -> None:
    while True:
        time.sleep(interval_seconds)
        try:
            action()
        except Exception:
            pass


def start_schedulers() -> None:
    global SCHEDULER_STARTED
    if SCHEDULER_STARTED:
        return
    SCHEDULER_STARTED = True
    threading.Thread(target=scheduler_loop, args=(YOUTUBE_UPLOAD_RETRY_INTERVAL_MINUTES * 60, retry_failed_youtube_uploads), daemon=True).start()
    threading.Thread(target=scheduler_loop, args=(60 * 60, cleanup_expired_outputs), daemon=True).start()


def ffmpeg_filter_resolution(resolution: str) -> str:
    width, _, height = resolution.partition("x")
    if width.isdigit() and height.isdigit():
        return f"{width}:{height}"
    return "1920:1080"


def compose_video(project: dict[str, Any], audio_path: Path, video_path: Path, duration: int, log_file: Path) -> None:
    visual = project.get("visual_config") or {}
    mode = visual.get("mode", "dark")
    resolution = visual.get("resolution", "1920x1080")
    filter_resolution = ffmpeg_filter_resolution(resolution)
    args = [FFMPEG_PATH, "-y"]

    asset = get_asset(visual["asset_id"]) if visual.get("asset_id") else None
    if asset and mode == "dark":
        mode = asset["asset_type"]
    if asset and mode not in {"image", "video"}:
        raise RuntimeError(f"Unsupported visual mode '{mode}' for asset '{asset['original_file_name']}'.")
    if asset and asset["asset_type"] != mode:
        raise RuntimeError(f"Visual mode '{mode}' does not match selected {asset['asset_type']} asset '{asset['original_file_name']}'.")

    if mode == "image" and asset:
        args.extend(["-loop", "1", "-i", asset["file_path"], "-i", str(audio_path), "-vf", f"scale={filter_resolution}:force_original_aspect_ratio=increase,crop={filter_resolution}"])
        args.extend(["-c:v", "libx264", "-tune", "stillimage"])
    elif mode == "video" and asset:
        args.extend(["-stream_loop", "-1", "-i", asset["file_path"], "-i", str(audio_path), "-vf", f"scale={filter_resolution}:force_original_aspect_ratio=increase,crop={filter_resolution}"])
        args.extend(["-c:v", "libx264"])
    else:
        args.extend(["-f", "lavfi", "-i", f"color=c=black:s={resolution}:r=24", "-i", str(audio_path), "-c:v", "libx264"])
    args.extend(["-t", str(duration), "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p", "-shortest", str(video_path)])
    run_command(args, log_file)


def render_worker(job_id: str, project_id: str) -> None:
    log_file = STORAGE_DIR / "logs" / f"{job_id}.log"
    try:
        update_job(job_id, status="preparing_assets", progress_percent=5, current_step="Preparing assets", started_at=now(), log_path=str(log_file))
        project = get_project(project_id)
        work_dir = STORAGE_DIR / "work" / job_id
        work_dir.mkdir(parents=True, exist_ok=True)
        duration = int(project["duration_seconds"])
        audio_path = STORAGE_DIR / "outputs" / "audio" / f"{project['slug']}-{job_id[:8]}.wav"
        video_path = STORAGE_DIR / "outputs" / "videos" / f"{project['slug']}-{job_id[:8]}.mp4"
        update_job(job_id, status="mixing_audio", progress_percent=25, current_step="Mixing audio")
        build_mix(project, audio_path, duration, log_file)
        update_job(job_id, status="composing_video", progress_percent=65, current_step="Composing video", output_audio_path=str(audio_path))
        compose_video(project, audio_path, video_path, duration, log_file)
        update_job(job_id, status="validating_output", progress_percent=90, current_step="Validating output")
        if not video_path.exists() or video_path.stat().st_size == 0:
            raise RuntimeError("FFmpeg did not create a playable MP4.")
        metadata_path = write_metadata_exports(get_project(project_id), job_id)
        update_job(
            job_id,
            status="completed",
            progress_percent=100,
            current_step="Completed",
            output_video_path=str(video_path),
            output_audio_path=str(audio_path),
            metadata_export_path=str(metadata_path),
            completed_at=now(),
        )
        update_project(project_id, ProjectPatch(status="rendered"))
        upload_render_job(job_id)
        shutil.rmtree(work_dir, ignore_errors=True)
    except Exception as exc:
        log_file.write_text(log_file.read_text(encoding="utf-8") + f"\nERROR: {exc}\n" if log_file.exists() else f"ERROR: {exc}\n", encoding="utf-8")
        update_job(job_id, status="failed", progress_percent=100, current_step="Failed", error_message=str(exc), completed_at=now(), log_path=str(log_file))
        update_project(project_id, ProjectPatch(status="failed"))


@app.post("/api/projects/{project_id}/render")
def create_render_job(project_id: str, payload: RenderRequest) -> dict[str, str]:
    project = get_project(project_id)
    checked = set(project.get("quality_checklist") or [])
    if not payload.confirm_quality_checklist and len(checked) < 5:
        raise HTTPException(400, "Quality checklist is incomplete. Confirm render to continue anyway.")
    job_id = make_id()
    created = now()
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO render_jobs
            (id, project_id, status, progress_percent, current_step, created_at, updated_at)
            VALUES (?, ?, 'queued', 0, 'Queued', ?, ?)
            """,
            (job_id, project_id, created, created),
        )
    update_project(project_id, ProjectPatch(status="rendering"))
    thread = threading.Thread(target=render_worker, args=(job_id, project_id), daemon=True)
    thread.start()
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/render-jobs/{job_id}")
def get_render_job(job_id: str) -> dict[str, Any]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM render_jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Render job not found")
    return row_to_dict(row)


@app.post("/api/render-jobs/{job_id}/cancel")
def cancel_render_job(job_id: str) -> dict[str, Any]:
    job = get_render_job(job_id)
    if job["status"] in {"completed", "failed"}:
        raise HTTPException(409, "Job is already finished")
    update_job(job_id, status="cancelled", current_step="Cancelled", completed_at=now())
    return get_render_job(job_id)


@app.get("/api/render-jobs/{job_id}/download-video")
def download_video(job_id: str) -> FileResponse:
    job = get_render_job(job_id)
    if not job.get("output_video_path"):
        raise HTTPException(404, "Video is not available yet")
    if not Path(job["output_video_path"]).exists():
        raise HTTPException(404, "Video has expired and was cleaned up")
    return FileResponse(job["output_video_path"], media_type="video/mp4", filename=Path(job["output_video_path"]).name)


@app.get("/api/render-jobs/{job_id}/download-metadata")
def download_metadata(job_id: str) -> FileResponse:
    job = get_render_job(job_id)
    if not job.get("metadata_export_path"):
        raise HTTPException(404, "Metadata is not available yet")
    if not Path(job["metadata_export_path"]).exists():
        raise HTTPException(404, "Metadata has expired and was cleaned up")
    return FileResponse(job["metadata_export_path"], media_type="text/plain", filename=Path(job["metadata_export_path"]).name)


@app.get("/api/render-jobs/{job_id}/logs")
def download_logs(job_id: str) -> FileResponse:
    job = get_render_job(job_id)
    if not job.get("log_path"):
        raise HTTPException(404, "Log is not available yet")
    return FileResponse(job["log_path"], media_type="text/plain", filename=Path(job["log_path"]).name)


@app.get("/api/presets")
def list_presets() -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM presets ORDER BY updated_at DESC").fetchall()
    return [row_to_dict(row) for row in rows]


@app.post("/api/presets")
def create_preset(payload: PresetCreate) -> dict[str, Any]:
    config = payload.config
    if payload.project_id:
        project = get_project(payload.project_id)
        config = {
            "project": {key: project[key] for key in ["theme", "niche", "target_use_case", "language", "duration_seconds", "description", "visual_config", "render_config", "metadata_config", "quality_checklist"]},
            "audio_layers": project["audio_layers"],
        }
    if not config:
        raise HTTPException(400, "Preset config or project_id is required")
    preset_id = make_id()
    created = now()
    with connect() as conn:
        conn.execute(
            "INSERT INTO presets (id, name, description, config, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (preset_id, payload.name, payload.description, json.dumps(config), created, created),
        )
        row = conn.execute("SELECT * FROM presets WHERE id = ?", (preset_id,)).fetchone()
    return row_to_dict(row)


@app.post("/api/presets/{preset_id}/projects")
def create_project_from_preset(preset_id: str, name: str = Form("Project from preset")) -> dict[str, Any]:
    with connect() as conn:
        preset = conn.execute("SELECT * FROM presets WHERE id = ?", (preset_id,)).fetchone()
    if not preset:
        raise HTTPException(404, "Preset not found")
    config = row_to_dict(preset)["config"]
    source = config.get("project", {})
    project = create_project(
        ProjectCreate(
            name=name,
            theme=source.get("theme", ""),
            niche=source.get("niche", "sleep soundscape"),
            target_use_case=source.get("target_use_case", "sleep"),
            language=source.get("language", "en"),
            duration_seconds=source.get("duration_seconds", 600),
        )
    )
    update_project(project["id"], ProjectPatch(visual_config=source.get("visual_config", {}), render_config=source.get("render_config", {}), metadata_config=source.get("metadata_config", {}), quality_checklist=source.get("quality_checklist", [])))
    for layer in config.get("audio_layers", []):
        create_audio_layer(project["id"], AudioLayerCreate(**{key: layer[key] for key in AudioLayerCreate.model_fields.keys() if key in layer}))
    return get_project(project["id"])


@app.delete("/api/presets/{preset_id}")
def delete_preset(preset_id: str) -> dict[str, bool]:
    with connect() as conn:
        conn.execute("DELETE FROM presets WHERE id = ?", (preset_id,))
    return {"ok": True}


if __name__ == "__main__":
    import uvicorn

    init_db()
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
