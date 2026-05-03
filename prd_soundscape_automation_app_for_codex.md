# PRD — Soundscape Automation Studio

## 1. Ringkasan Produk

**Nama produk kerja:** Soundscape Automation Studio  
**Jenis produk:** Web application + background job worker untuk membuat video YouTube faceless niche soundscape/sleep ambience secara semi-otomatis.  
**Target pengguna awal:** Solo creator/developer yang ingin memproduksi konten soundscape panjang untuk YouTube dengan workflow terstruktur, repeatable, dan aman dari risiko low-effort/copyright sebisa mungkin.  
**Platform:** Desktop web app, berjalan lokal terlebih dahulu, kemudian bisa di-deploy ke VPS/cloud.

Produk ini memungkinkan user membuat project soundscape seperti “Heavy Tropical Rain in Indonesian Jungle at Night — 8 Hours” dengan memilih template, layer audio, durasi, visual, metadata YouTube, lalu sistem akan memproses audio-video menggunakan Python/FFmpeg dan menghasilkan file MP4 siap upload.

Fokus MVP bukan auto-spam upload, tetapi membuat content production studio yang:

1. Menghasilkan audio ambience original dari layer/samples/generative audio.
2. Menggabungkan visual static/loop sederhana dengan audio panjang.
3. Membuat metadata YouTube yang SEO-friendly.
4. Menyimpan setiap project, asset, preset, dan hasil render.
5. Memberikan quality checklist agar konten tidak terlihat generik/low-effort.

---

## 2. Latar Belakang

User ingin membangun aplikasi untuk membuat konten YouTube faceless yang berpotensi monetisasi, khususnya niche soundscape/sleep ambience seperti hujan, hutan, ombak, thunderstorm, white noise, café ambience, dan ambience tematik lainnya.

Dibanding lofi music, soundscape lebih sesuai untuk automation karena tidak selalu membutuhkan komposisi musik, relatif lebih mudah dibuat secara programmatic, dan bisa dibuat dengan durasi panjang. Namun, karena konten AI/faceless semakin kompetitif, produk harus membantu creator membuat konten yang lebih spesifik, original, dan punya positioning, bukan sekadar “rain sound 10 hours” generik.

---

## 3. Goals dan Non-Goals

## 3.1 Goals MVP

1. User dapat membuat project soundscape dari dashboard.
2. User dapat memilih atau meng-upload audio layer seperti rain, thunder, birds, wind, forest, fire, ocean, brown noise, white noise.
3. User dapat melakukan mixing audio dasar:
   - Volume per layer.
   - Fade in/out.
   - Looping.
   - Random offset.
   - Panning sederhana jika memungkinkan.
4. User dapat menghasilkan audio final berdurasi panjang, minimal 30 menit sampai 8 jam.
5. User dapat memilih visual:
   - Static image.
   - Simple animated loop dengan FFmpeg filter atau video background pendek yang di-loop.
6. User dapat render output MP4 final.
7. User dapat generate title, description, tags, dan thumbnail prompt dengan AI provider opsional.
8. User dapat melihat status job rendering.
9. User dapat menyimpan preset agar workflow bisa dipakai ulang.
10. User dapat melihat checklist kualitas dan monetization-readiness sebelum export.

## 3.2 Goals Post-MVP

1. Integrasi YouTube Data API untuk upload/schedule.
2. Integrasi AI audio generation provider seperti ElevenLabs SFX, Stable Audio, atau model open-source.
3. Integrasi image generation provider untuk background visual.
4. Batch generation: generate 10–50 variasi dari satu template.
5. Analytics tracking sederhana setelah upload.
6. Multi-channel support.
7. Worker distributed untuk render paralel.
8. Template marketplace/private template library.

## 3.3 Non-Goals MVP

1. Tidak perlu auto-upload ke YouTube di MVP.
2. Tidak perlu full music composition engine.
3. Tidak perlu built-in video editor kompleks seperti timeline drag-and-drop.
4. Tidak perlu mobile app.
5. Tidak perlu multi-user SaaS di fase pertama.
6. Tidak perlu payment/subscription di fase pertama.
7. Tidak perlu guarantee monetisasi YouTube.

---

## 4. Target User Persona

## 4.1 Primary Persona — Solo Automation Creator

**Profil:** Developer/creator yang ingin membuat channel YouTube faceless dengan workflow otomatis.  
**Skill:** Paham basic tech, bisa menjalankan aplikasi lokal, familiar dengan FFmpeg/Python secara umum.  
**Motivasi:** Ingin membuat banyak konten evergreen dengan biaya rendah.  
**Pain points:**

- Susah membuat video panjang secara manual.
- Susah membuat variasi audio agar tidak monoton.
- Tidak ingin rekaman alam selama berjam-jam.
- Ingin workflow repeatable.
- Ingin menghindari copyright claim.
- Ingin metadata SEO tanpa menulis manual setiap kali.

## 4.2 Secondary Persona — Faceless Channel Operator

**Profil:** Orang non-teknis yang ingin menjalankan channel soundscape dengan sistem semi-otomatis.  
**Motivasi:** Produksi konten rutin.  
**Pain points:** Butuh UI mudah, preset, dan output siap upload.

MVP tetap dioptimalkan untuk persona pertama.

---

## 5. Prinsip Produk

1. **Original-first:** Sistem harus mendorong kombinasi layer, metadata, dan visual yang cukup unik.
2. **Human-in-the-loop:** User tetap review sebelum export/upload.
3. **Repeatable:** Semua setting project bisa disimpan sebagai preset.
4. **Local-first:** MVP bisa berjalan lokal tanpa cloud cost besar.
5. **Transparent processing:** User bisa melihat job sedang di tahap apa.
6. **Safe by design:** Ada checklist copyright, audio source, dan YouTube reuse risk.
7. **Long-form optimized:** Render pipeline harus mampu memproses file panjang.

---

## 6. Definisi Produk MVP

Aplikasi terdiri dari 4 komponen utama:

1. **Frontend Web App**
   - Dashboard project.
   - Project editor.
   - Asset manager.
   - Preset manager.
   - Render job monitor.

2. **Backend API**
   - CRUD project, assets, presets, render jobs.
   - Trigger render job.
   - Generate metadata.
   - Serve output files.

3. **Worker Pipeline**
   - Audio mixing.
   - Audio extension/looping.
   - Visual composition.
   - FFmpeg rendering.
   - Output validation.

4. **Storage**
   - Local filesystem untuk assets dan output.
   - Database untuk metadata.

---

## 7. Recommended Tech Stack

## 7.1 Frontend

- Framework: Next.js atau React + Vite.
- Language: TypeScript.
- UI: Tailwind CSS + shadcn/ui.
- State management: Zustand atau React Query.
- Forms: React Hook Form + Zod.
- File upload: Browser file upload to backend.

## 7.2 Backend

Recommended option untuk MVP:

- Python FastAPI.
- SQLAlchemy ORM.
- PostgreSQL atau SQLite untuk local MVP.
- Pydantic schemas.
- Celery/RQ/Dramatiq untuk background job.
- Redis sebagai broker jika memakai Celery/RQ.

Alternative jika ingin Java:

- Spring Boot untuk API.
- Python worker tetap terpisah untuk audio/video pipeline.

Untuk Codex, prioritaskan FastAPI agar pipeline Python lebih natural.

## 7.3 Audio/Video Processing

- FFmpeg wajib ter-install di environment.
- Python libraries:
  - pydub untuk audio mixing sederhana.
  - numpy/scipy untuk generate noise.
  - pedalboard untuk EQ/reverb/compression jika tersedia.
  - librosa optional untuk analysis.
  - moviepy optional, tetapi FFmpeg command langsung lebih direkomendasikan untuk performa.

## 7.4 AI Integration Optional

MVP harus tetap jalan tanpa AI provider.

AI provider digunakan untuk:

- Generate title.
- Generate description.
- Generate tags.
- Generate thumbnail prompt.
- Generate scene concept.

Provider interface harus dibuat generic agar bisa diganti.

---

## 8. Core User Flow

## 8.1 Create Soundscape Project

1. User buka dashboard.
2. User klik “New Project”.
3. User mengisi:
   - Project name.
   - Niche/sub-niche.
   - Target duration.
   - Target use case: sleep, focus, meditation, study, relax.
   - Theme/location: Indonesian rainforest, Bali beach, Jakarta rain, mountain cabin, etc.
4. User memilih template awal atau blank project.
5. Sistem membuat project draft.

## 8.2 Add Audio Layers

1. User masuk Project Editor.
2. User klik “Add Audio Layer”.
3. User memilih:
   - Upload file audio.
   - Generate procedural noise.
   - Pick from local sample library.
4. User mengatur:
   - Layer name.
   - Volume.
   - Start offset.
   - Loop mode.
   - Fade in/out.
   - Randomization.
   - Effects.
5. User preview 30–120 detik sample mix.

## 8.3 Configure Visual

1. User memilih visual source:
   - Upload image.
   - Upload short video loop.
   - Use solid dark screen.
   - Use generated background prompt only.
2. User memilih output resolution:
   - 1920x1080 default.
   - 3840x2160 optional post-MVP.
3. User mengatur visual effects:
   - Slow zoom.
   - Rain overlay optional.
   - Dark mode overlay.
   - Text overlay optional.

## 8.4 Generate Metadata

1. User klik “Generate Metadata”.
2. User memilih target audience dan language:
   - English global.
   - Indonesian.
   - Mixed SEO.
3. Sistem menghasilkan:
   - 5 title options.
   - Description.
   - Tags.
   - Hashtags.
   - Thumbnail prompt.
4. User dapat edit manual.

## 8.5 Render Video

1. User klik “Render”.
2. Sistem menampilkan pre-render checklist:
   - Audio source clear.
   - Visual source clear.
   - Duration valid.
   - Metadata complete.
   - No obvious copyrighted music.
   - Content originality score/manual checklist.
3. User confirm render.
4. Backend membuat render job.
5. Worker memproses:
   - Prepare assets.
   - Build audio mix.
   - Extend audio.
   - Render video.
   - Validate output.
6. User melihat progress.
7. Setelah selesai, user dapat download MP4 dan metadata TXT/JSON.

---

## 9. Functional Requirements

## 9.1 Dashboard

### Description
Dashboard menampilkan daftar project dan status terakhir.

### Requirements

- User dapat melihat list project.
- User dapat search project by name.
- User dapat filter by status:
  - Draft.
  - Ready to render.
  - Rendering.
  - Rendered.
  - Failed.
- User dapat membuat project baru.
- User dapat duplicate project.
- User dapat delete project.

### Acceptance Criteria

- Given user membuka dashboard, then sistem menampilkan project dari database.
- Given user klik New Project, then sistem membuka form create project.
- Given user duplicate project, then semua setting project tersalin tetapi output file tidak ikut tersalin.

---

## 9.2 Project Editor

### Description
Halaman utama untuk mengatur audio, visual, metadata, dan render config.

### Requirements

Project editor memiliki sections:

1. Project Overview.
2. Audio Layers.
3. Visual Settings.
4. Metadata.
5. Render Settings.
6. Quality Checklist.

### Acceptance Criteria

- User dapat edit project name, theme, duration, and description.
- Perubahan tersimpan otomatis atau via Save button.
- Jika field required belum lengkap, tombol Render disabled.

---

## 9.3 Asset Manager

### Description
User dapat upload dan mengelola audio/image/video assets.

### Supported Asset Types MVP

Audio:

- .wav
- .mp3
- .flac
- .ogg

Image:

- .png
- .jpg
- .jpeg
- .webp

Video:

- .mp4
- .mov optional

### Requirements

- Upload asset.
- Rename asset.
- Delete asset jika tidak sedang dipakai project.
- Preview audio/image/video.
- Store metadata:
  - File name.
  - File type.
  - Duration for audio/video.
  - Size.
  - Source/license note.
  - Created at.

### Acceptance Criteria

- Upload file invalid harus ditolak dengan error jelas.
- Audio preview dapat diputar di browser.
- Asset yang dipakai project tidak boleh dihapus tanpa warning.

---

## 9.4 Audio Layer System

### Description
Audio layer adalah komponen suara yang digabungkan menjadi final ambience.

### Audio Layer Fields

- id.
- project_id.
- asset_id nullable for procedural noise.
- layer_type:
  - uploaded_sample.
  - procedural_noise.
  - generated_ai placeholder.
- name.
- volume_db.
- start_offset_seconds.
- loop_enabled.
- fade_in_seconds.
- fade_out_seconds.
- random_start_enabled.
- random_volume_min_db.
- random_volume_max_db.
- pan.
- effect_config JSON.
- sort_order.

### Requirements

- User dapat add/edit/delete/reorder layer.
- User dapat mute/solo layer untuk preview.
- User dapat set volume dalam dB.
- User dapat generate procedural noise:
  - white noise.
  - pink noise optional.
  - brown noise.
- User dapat preview short mix.

### Acceptance Criteria

- Jika project duration 8 jam, layer pendek harus dapat di-loop tanpa berhenti.
- Random start harus membuat variasi audio antar render.
- Preview mix tidak perlu render full video.

---

## 9.5 Audio Mixing Engine

### Description
Worker membuat final audio berdasarkan project config.

### Requirements

- Input: Project audio layer config.
- Output: final_audio.wav atau final_audio.mp3.
- Support duration up to 8 hours MVP.
- Normalize output agar tidak clipping.
- Apply fade global di awal dan akhir.
- Handle missing file gracefully.

### Suggested Implementation

1. Convert all audio layers to common format:
   - sample rate 44.1kHz or 48kHz.
   - stereo.
   - wav intermediate.
2. For each layer:
   - Load audio.
   - Apply volume.
   - Loop to target duration.
   - Apply random offset if enabled.
   - Apply fades.
3. Overlay all layers.
4. Normalize final mix to safe peak.
5. Export final WAV.

### Acceptance Criteria

- Render 5-minute test project works in under reasonable time locally.
- Output audio duration equals target duration ±1 second.
- No clipping above 0 dBFS.
- If one layer fails, job fails with useful error.

---

## 9.6 Visual Composer

### Description
Worker membuat video dari visual source dan final audio.

### Visual Modes MVP

1. Static image mode.
2. Dark screen mode.
3. Short video loop mode.

### Requirements

- Static image converted into video duration same as audio.
- Support resolution 1920x1080.
- Optional slow zoom/pan effect.
- Short video loop repeated until duration matches audio.
- Combine audio and video into MP4.

### FFmpeg Output Defaults

- Container: mp4.
- Video codec: h264/libx264.
- Audio codec: aac.
- FPS: 24 or 30.
- Resolution: 1920x1080.
- Pixel format: yuv420p.

### Acceptance Criteria

- Output MP4 playable in VLC/browser.
- Duration matches audio duration.
- File size is reasonable for long video.
- Render logs saved.

---

## 9.7 Metadata Generator

### Description
Generate YouTube metadata based on project theme and target audience.

### Fields Generated

- title_options: array of strings.
- selected_title.
- description.
- tags.
- hashtags.
- thumbnail_text_options.
- thumbnail_prompt.

### Requirements

- AI provider optional.
- If AI key not configured, fallback to template-based generation.
- User can edit all metadata manually.
- Metadata export as .txt and .json.

### Example Title Patterns

- “Heavy Tropical Rain in Indonesian Jungle at Night — 8 Hours for Deep Sleep”
- “Bali Rainforest Ambience with Distant Thunder — Sleep, Relax, Focus”
- “Jakarta Night Rain Sounds on Window — 4 Hours Dark Screen”

### Acceptance Criteria

- Generate Metadata button returns at least 5 title options.
- Description includes source/originality note if user configured it.
- User can copy metadata to clipboard.

---

## 9.8 Preset System

### Description
Preset menyimpan kombinasi layer, visual style, render settings, dan metadata pattern.

### Requirements

- Save current project as preset.
- Create new project from preset.
- Edit preset name and description.
- Delete preset.

### Acceptance Criteria

- Project created from preset contains same config but no rendered output.
- Preset can be reused multiple times.

---

## 9.9 Render Job System

### Description
Render berjalan sebagai background job agar UI tidak freeze.

### Render Job Status

- queued.
- preparing_assets.
- mixing_audio.
- composing_video.
- validating_output.
- completed.
- failed.
- cancelled.

### Requirements

- User can start render.
- User can see progress status.
- User can cancel queued/running job if possible.
- Logs saved per job.
- Failed jobs show error message.
- Completed jobs show output file path and download button.

### Acceptance Criteria

- Creating render job immediately returns job id.
- UI polls job status every few seconds or uses WebSocket/SSE.
- Failed job does not corrupt project data.

---

## 9.10 Quality Checklist

### Description
Checklist membantu user menghindari konten generik, copyright issue, dan reuse risk.

### Checklist Items MVP

- Audio source/license noted.
- No copyrighted music used.
- At least 2 audio layers or one clearly original generated layer.
- Theme is specific, not generic.
- Title is not misleading.
- Description includes original ambience/use-case explanation.
- Visual source/license noted.
- Duration selected intentionally.
- Preview checked by user.

### Requirements

- Checklist can be manually checked.
- Render button may warn if checklist incomplete, but not necessarily block.
- Project stores checklist state.

### Acceptance Criteria

- User sees warning before render if high-risk items unchecked.

---

## 10. Data Model

## 10.1 Project

Fields:

- id: UUID/string.
- name: string.
- slug: string.
- theme: string.
- niche: string.
- target_use_case: enum sleep/focus/meditation/study/relax/other.
- language: enum en/id/mixed.
- duration_seconds: integer.
- status: enum draft/ready/rendering/rendered/failed.
- visual_config: JSON.
- render_config: JSON.
- metadata_config: JSON.
- quality_checklist: JSON.
- created_at.
- updated_at.

## 10.2 Asset

Fields:

- id.
- file_name.
- original_file_name.
- file_path.
- asset_type: enum audio/image/video.
- mime_type.
- size_bytes.
- duration_seconds nullable.
- width nullable.
- height nullable.
- source_note nullable.
- license_note nullable.
- created_at.

## 10.3 AudioLayer

Fields:

- id.
- project_id.
- asset_id nullable.
- layer_type.
- name.
- volume_db.
- start_offset_seconds.
- loop_enabled.
- fade_in_seconds.
- fade_out_seconds.
- random_start_enabled.
- random_volume_min_db nullable.
- random_volume_max_db nullable.
- pan nullable.
- effect_config JSON.
- sort_order.
- is_muted boolean.
- created_at.
- updated_at.

## 10.4 Preset

Fields:

- id.
- name.
- description.
- config JSON.
- created_at.
- updated_at.

## 10.5 RenderJob

Fields:

- id.
- project_id.
- status.
- progress_percent.
- current_step.
- error_message nullable.
- log_path nullable.
- output_video_path nullable.
- output_audio_path nullable.
- metadata_export_path nullable.
- started_at nullable.
- completed_at nullable.
- created_at.
- updated_at.

---

## 11. API Specification

Base URL: `/api`

## 11.1 Projects

### GET `/projects`
Return list projects.

Query params:

- q optional.
- status optional.

### POST `/projects`
Create project.

Request:

```json
{
  "name": "Bali Rainforest Night Ambience",
  "theme": "Bali rainforest with distant thunder",
  "niche": "sleep soundscape",
  "target_use_case": "sleep",
  "language": "en",
  "duration_seconds": 28800
}
```

### GET `/projects/{id}`
Return project detail with audio layers and latest render job.

### PATCH `/projects/{id}`
Update project.

### DELETE `/projects/{id}`
Delete project.

### POST `/projects/{id}/duplicate`
Duplicate project.

---

## 11.2 Assets

### GET `/assets`
List assets.

### POST `/assets/upload`
Upload asset multipart/form-data.

Fields:

- file.
- source_note optional.
- license_note optional.

### GET `/assets/{id}`
Get asset metadata.

### DELETE `/assets/{id}`
Delete asset.

---

## 11.3 Audio Layers

### POST `/projects/{project_id}/audio-layers`
Add audio layer.

### PATCH `/audio-layers/{id}`
Update audio layer.

### DELETE `/audio-layers/{id}`
Delete audio layer.

### POST `/projects/{project_id}/audio-layers/reorder`
Reorder layers.

### POST `/projects/{project_id}/preview-audio`
Generate short preview audio.

Request:

```json
{
  "preview_seconds": 60
}
```

Response:

```json
{
  "preview_url": "/outputs/previews/project-id-preview.wav"
}
```

---

## 11.4 Metadata

### POST `/projects/{project_id}/generate-metadata`
Generate metadata.

Request:

```json
{
  "provider": "template",
  "audience": "global sleep audience",
  "tone": "calm SEO-friendly"
}
```

Response:

```json
{
  "title_options": [],
  "description": "",
  "tags": [],
  "hashtags": [],
  "thumbnail_prompt": ""
}
```

### PATCH `/projects/{project_id}/metadata`
Save edited metadata.

---

## 11.5 Render Jobs

### POST `/projects/{project_id}/render`
Create render job.

Request:

```json
{
  "confirm_quality_checklist": true
}
```

Response:

```json
{
  "job_id": "uuid",
  "status": "queued"
}
```

### GET `/render-jobs/{job_id}`
Get render status.

### POST `/render-jobs/{job_id}/cancel`
Cancel job.

### GET `/render-jobs/{job_id}/download-video`
Download MP4.

### GET `/render-jobs/{job_id}/download-metadata`
Download metadata.

---

## 12. Worker Pipeline Detail

## 12.1 Render Job Algorithm

Pseudo-flow:

1. Load project and validate config.
2. Create working directory:
   - `/storage/work/{job_id}`
3. Copy/prepare assets.
4. Generate final audio:
   - Convert layers.
   - Loop/extend.
   - Apply volume/effects.
   - Mix.
   - Normalize.
   - Export WAV.
5. Generate video:
   - If static image, create video stream with image loop.
   - If dark screen, create black video.
   - If video loop, loop video source.
   - Combine with audio.
6. Validate output:
   - Duration check.
   - File exists.
   - FFprobe metadata.
7. Export metadata files.
8. Mark completed.

## 12.2 Folder Structure

Recommended local storage:

```text
storage/
  assets/
    audio/
    images/
    videos/
  outputs/
    videos/
    audio/
    metadata/
    previews/
  work/
    {job_id}/
  logs/
    {job_id}.log
```

## 12.3 FFmpeg Examples

Static image + audio:

```bash
ffmpeg -loop 1 -i background.jpg -i final_audio.wav \
  -c:v libx264 -tune stillimage -c:a aac -b:a 192k \
  -pix_fmt yuv420p -shortest output.mp4
```

Dark screen + audio:

```bash
ffmpeg -f lavfi -i color=c=black:s=1920x1080:r=24 -i final_audio.wav \
  -c:v libx264 -c:a aac -b:a 192k -pix_fmt yuv420p \
  -shortest output.mp4
```

Video loop + audio:

```bash
ffmpeg -stream_loop -1 -i visual_loop.mp4 -i final_audio.wav \
  -c:v libx264 -c:a aac -b:a 192k -pix_fmt yuv420p \
  -shortest output.mp4
```

---

## 13. Frontend Pages

## 13.1 `/`
Redirect to `/projects`.

## 13.2 `/projects`
Dashboard list project.

Components:

- ProjectList.
- ProjectCard.
- NewProjectButton.
- SearchInput.
- StatusFilter.

## 13.3 `/projects/new`
Create project form.

Fields:

- name.
- theme.
- niche.
- target use case.
- language.
- duration.
- template optional.

## 13.4 `/projects/[id]`
Project editor.

Components:

- ProjectHeader.
- AudioLayerPanel.
- VisualSettingsPanel.
- MetadataPanel.
- RenderSettingsPanel.
- QualityChecklistPanel.
- RenderJobPanel.

## 13.5 `/assets`
Asset manager.

Components:

- UploadAsset.
- AssetGrid.
- AssetPreviewModal.

## 13.6 `/presets`
Preset manager.

---

## 14. UI/UX Requirements

## 14.1 Design Style

- Clean dashboard.
- Dark-friendly UI preferred because audio/video creator workflow.
- Large clear render status.
- Avoid clutter.
- Use cards and tabs.

## 14.2 Important UX Details

- Render button must be visually separated and require confirmation.
- Long duration warning:
  - If duration > 2 hours, show estimated file size warning.
- Quality checklist warning before render.
- Error messages must be actionable.
- User should be able to copy metadata easily.

---

## 15. Configuration

Environment variables:

```env
APP_ENV=local
DATABASE_URL=sqlite:///./soundscape.db
STORAGE_DIR=./storage
REDIS_URL=redis://localhost:6379/0
FFMPEG_PATH=ffmpeg
FFPROBE_PATH=ffprobe
AI_PROVIDER=none
OPENAI_API_KEY=
ELEVENLABS_API_KEY=
YOUTUBE_API_ENABLED=false
```

MVP must work with:

```env
AI_PROVIDER=none
```

---

## 16. Error Handling

## 16.1 Common Errors

- Missing FFmpeg.
- Invalid file format.
- Audio duration cannot be read.
- Asset file missing from disk.
- Render cancelled.
- Render failed because disk space insufficient.
- AI provider key missing.

## 16.2 Requirements

- Backend returns structured error:

```json
{
  "error": {
    "code": "FFMPEG_NOT_FOUND",
    "message": "FFmpeg is not installed or not found in PATH.",
    "details": {}
  }
}
```

- Worker writes log file for every job.
- UI shows friendly message and link/button to view logs.

---

## 17. Security and Safety

## 17.1 File Upload Safety

- Validate file extension and MIME type.
- Limit max file size configurable.
- Store files outside source code folder.
- Sanitize file names.
- Do not execute uploaded files.

## 17.2 Copyright/Policy Safety

- Each asset should have optional source/license note.
- UI should warn against copyrighted music.
- Metadata should not claim “recorded in Bali” unless user confirms actual source.
- Prefer wording like “Bali-inspired rainforest ambience” if generated/simulated.

## 17.3 YouTube Monetization Risk Guardrails

- Avoid encouraging mass low-effort duplicate uploads.
- Encourage unique theme, layering, visual identity, and metadata.
- Include checklist item for originality.
- Batch generation post-MVP should include variation requirements.

---

## 18. Performance Requirements

## 18.1 MVP

- 5-minute render should complete successfully on normal laptop.
- 1-hour render should be supported.
- 8-hour render should be supported, but may take significant time.
- UI must remain responsive during render.

## 18.2 Optimization Notes

- Avoid loading entire 8-hour uncompressed audio into memory if memory issue occurs.
- For MVP, pydub is acceptable; if memory becomes a problem, move to FFmpeg filter_complex streaming approach.
- Store intermediate WAV carefully because file size can be large.

---

## 19. Testing Requirements

## 19.1 Unit Tests

- Project CRUD.
- Asset validation.
- Metadata template generation.
- Audio layer config validation.
- Render job state transitions.

## 19.2 Integration Tests

- Upload audio + image.
- Create project.
- Add layer.
- Generate preview.
- Render 10-second video.
- Validate output exists.

## 19.3 Manual QA Scenarios

1. Create dark screen brown noise 10-minute video.
2. Create rain + thunder + birds 10-minute video.
3. Create project from preset.
4. Render with missing asset and verify failure message.
5. Cancel queued job.
6. Export metadata.

---

## 20. Acceptance Criteria for MVP Release

MVP dianggap selesai jika:

1. User bisa create project.
2. User bisa upload audio and image assets.
3. User bisa add multiple audio layers.
4. User bisa generate 60-second preview audio.
5. User bisa configure static image or dark screen visual.
6. User bisa generate metadata via template fallback.
7. User bisa render MP4 minimal 10 minutes.
8. User bisa render MP4 1 hour without app crash.
9. User bisa download output video.
10. User bisa save project as preset.
11. Render job status visible in UI.
12. Error logs visible when render fails.
13. README explains how to install and run app locally.

---

## 21. Suggested Implementation Plan for Codex

## Phase 1 — Repository Setup

Tasks:

1. Create monorepo structure:

```text
soundscape-studio/
  apps/
    web/
    api/
  workers/
    renderer/
  storage/
  docker-compose.yml
  README.md
```

2. Setup FastAPI backend.
3. Setup React/Next frontend.
4. Setup database models.
5. Setup local storage folders.
6. Add healthcheck endpoints.

Definition of Done:

- `docker-compose up` or local commands start web + api.
- API healthcheck works.
- Frontend opens dashboard.

## Phase 2 — Project and Asset CRUD

Tasks:

1. Implement Project model/API.
2. Implement Asset model/API.
3. Implement file upload.
4. Implement asset preview endpoints.
5. Build dashboard UI.
6. Build asset manager UI.

Definition of Done:

- User can create project and upload assets from UI.

## Phase 3 — Audio Layer Editor

Tasks:

1. Implement AudioLayer model/API.
2. Build audio layer UI.
3. Implement reorder/mute/volume settings.
4. Implement preview audio generation.

Definition of Done:

- User can add 2 audio layers and generate preview WAV.

## Phase 4 — Render Worker

Tasks:

1. Implement render job model/API.
2. Implement background queue.
3. Implement audio mixing pipeline.
4. Implement FFmpeg video composition.
5. Implement job logs.
6. Implement output download.

Definition of Done:

- User can render video from UI and download MP4.

## Phase 5 — Metadata and Presets

Tasks:

1. Implement template metadata generator.
2. Build metadata editor UI.
3. Implement preset save/load.
4. Export metadata JSON/TXT.

Definition of Done:

- User can create project from preset and export metadata.

## Phase 6 — QA, Polish, Documentation

Tasks:

1. Add tests.
2. Add README.
3. Add installation troubleshooting.
4. Improve UI empty states.
5. Add quality checklist warning.

Definition of Done:

- MVP meets release acceptance criteria.

---

## 22. Codex Build Instructions

When using Codex, instruct it to follow these constraints:

1. Build MVP first; do not implement YouTube upload until MVP passes.
2. Keep AI providers optional.
3. Prefer simple working implementation over complex architecture.
4. Add clear README commands.
5. Include sample assets or scripts to generate procedural test audio.
6. Include a 10-second render test to validate FFmpeg pipeline.
7. Avoid hardcoding absolute local paths.
8. Use environment variables for storage and FFmpeg paths.
9. Log every render step.
10. Make errors visible in UI.

Suggested first Codex prompt:

```text
Build the MVP for Soundscape Automation Studio based on the PRD in this repository. Start with repository setup, FastAPI backend, React/Next frontend, SQLite database, local storage, project CRUD, asset upload, and a minimal dashboard. Do not implement all features at once. Create clean commits or separate task branches per phase. Keep AI provider integrations optional and disabled by default.
```

Suggested second Codex prompt after Phase 1:

```text
Implement the audio layer system and preview generation. Add backend models and endpoints for audio layers, allow users to attach uploaded audio assets to a project, set volume/fade/loop settings, and generate a 60-second preview WAV using Python. Add frontend controls for this in the project editor.
```

Suggested third Codex prompt after Phase 3:

```text
Implement render jobs and the FFmpeg worker. The worker should mix project audio layers into a final audio file, combine it with a static image or dark screen, produce an MP4, save logs, update job status, and expose a download endpoint. Add a UI render panel with polling status.
```

---

## 23. Future Enhancements

## 23.1 YouTube Upload

Features:

- OAuth connection.
- Upload video.
- Set title/description/tags.
- Schedule publish.
- Store YouTube video ID.

## 23.2 Batch Generator

Features:

- Generate many project variants from template.
- Randomize layer volumes/offsets.
- Randomize metadata titles.
- Prevent duplicate content by requiring uniqueness threshold.

## 23.3 AI Sound Generation

Features:

- Text-to-sound prompt.
- Generate rain/thunder/forest/fire/ocean sounds.
- Save generated sounds as assets.
- Track provider and prompt used.

## 23.4 Thumbnail Studio

Features:

- Generate thumbnail prompt.
- Integrate image generation provider.
- Add text overlay templates.
- Export 1280x720 thumbnail.

## 23.5 Analytics

Features:

- Track published videos.
- Manually input views/watch time/revenue.
- Calculate best-performing themes.
- Recommend next content ideas.

---

## 24. Open Questions

1. Should MVP use SQLite only, or PostgreSQL from the start?
2. Should frontend be Next.js or Vite React?
3. Should render queue use Celery + Redis or simpler in-process background tasks for MVP?
4. Should generated output default to 30 minutes for testing and allow 8 hours only after validation?
5. Should the first release be local-only, or Dockerized from day one?
6. Which AI provider should be integrated first after MVP?

Recommended answers for MVP:

1. SQLite first.
2. Next.js or Vite React; choose whichever Codex can scaffold fastest.
3. Use RQ/Celery if Dockerized; otherwise simple worker process is acceptable.
4. Default test duration 10 minutes; allow custom up to 8 hours.
5. Dockerized from day one if possible.
6. Metadata AI first, audio AI later.

---

## 25. Success Metrics

## Product Metrics

- Time to create first video project.
- Successful render rate.
- Average render failure reasons.
- Number of reusable presets created.
- Number of output videos generated.

## Creator Metrics Manual/Post-MVP

- Videos uploaded.
- Views per video.
- Average view duration.
- Subscriber growth.
- Watch hours.
- Revenue after monetization.

---

## 26. MVP Example Scenario

User wants to create:

“Heavy Tropical Rain in Indonesian Jungle at Night — 8 Hours for Deep Sleep”

Steps:

1. Create project.
2. Upload rain_loop.wav, thunder.wav, night_birds.wav, jungle_background.jpg.
3. Add rain as base layer volume -3 dB.
4. Add thunder random offset volume -12 dB.
5. Add birds low volume -18 dB.
6. Set duration 8 hours.
7. Select static image visual with slow zoom.
8. Generate metadata.
9. Complete checklist.
10. Render.
11. Download MP4 and metadata.
12. Upload manually to YouTube.

Expected output:

- `/storage/outputs/videos/heavy-tropical-rain-indonesian-jungle-night-8h.mp4`
- `/storage/outputs/metadata/heavy-tropical-rain-indonesian-jungle-night-8h.txt`
- Render log available.

---

## 27. Final Product Definition

Soundscape Automation Studio is not merely a video generator. It is a repeatable production system for creating long-form, faceless, original-leaning soundscape content with structured project management, audio layering, visual composition, metadata generation, and render automation.

The MVP should prioritize reliability and clear workflow over fancy AI features. Once the core render pipeline works, AI generation, YouTube upload, and batch automation can be

