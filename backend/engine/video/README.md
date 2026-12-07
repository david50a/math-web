# ThetaWise Video Engine

Production-ready modular AI educational video generation engine integrated into **ThetaWise**.

## Architecture

1. **Axiom Adapter (`adapters/axiom_adapter.py`)**: Consumes ThetaWise's existing symbolic and multi-domain solvers (`algebra.py`, `derivative.py`, `integral.py`, `linear_algebra_solver.py`, `eigenvalues_and_eigenvector.py`, `stats_engine.py`, `geometry.py`, `trigonometry.py`, `engine/core/orchestrator.py`) without duplicating solving logic, producing a strictly validated `NormalizedSolution`.
2. **Teaching Engine (`knowledge/`, `adapters/llm_adapter.py`, `planning/`)**: Combines the structured Teaching Knowledge Layer (Math, Physics, CS), provider-independent `LLMAdapter` (local Ollama + cloud OpenAI/NVIDIA/Gemini + deterministic fallback templates), `TeachingPlanner`, `NarrationPlanner` (English & Hebrew), and `ScenePlanner`. Every mathematical step references a verified `step_id` from Axiom.
3. **ThetaWise Scene DSL (`models/scene_schema.py`, `validation/scene_validator.py`)**: Renderer-independent Pydantic schema defining 16 visual primitives (`Text`, `Equation`, `EquationTransform`, `Highlight`, `Arrow`, `Graph`, `Diagram`, `Shape`, `Matrix`, `CodeBlock`, `Timeline`, `Camera`, `Narration`, `Subtitle`, `Image`, `Transition`), animations, transitions, and strict security validation (zero arbitrary code execution).
4. **Hybrid Rendering (`renderers/` + `frontend/remotion/`)**:
   - **Manim CE Renderer** (`manim_renderer.py`, `manim_components.py`, `manim_scene_runner.py`): Component-based math/graph/matrix/transform animations for `1920x1080` landscape and `1080x1920` vertical formats.
   - **Remotion Renderer** (`remotion_renderer.py` + `frontend/remotion/`): React/TypeScript motion-graphics compositions sharing the exact same Scene DSL JSON, with automatic Manim fallback via `HybridRendererRouter`.
5. **Audio & Subtitles (`audio/`, `renderers/subtitle_renderer.py`)**: Provider-independent `TTSEngine` (`PiperTTSProvider` -> `EdgeTTSProvider` -> `WindowsSAPITTSProvider` -> `SyntheticFallbackTTSProvider`), actual `ffprobe` audio duration alignment (`AudioSynchronizer`), background music mixing (`AudioMixer`), and English LTR + Hebrew RTL SRT/WebVTT/ASS subtitles.
6. **FFmpeg Composer (`composer/ffmpeg_composer.py`)**: Normalizes clips, concatenates scenes, muxes audio, burns/embeds subtitles, and validates output MP4s via `ffprobe`.
7. **Background Worker, Database & API (`core/`, `storage/`, `api/video_routes.py`, `backend/db/`)**: Persistent `VideoJob` / `VideoLesson` / `VideoAsset` SQLAlchemy tables, isolated non-public asset storage (`backend/storage/video_engine/`), resumable checkpointing, content-addressed scene caching, SSE progress streaming, auth/ownership/tier checks, and contextual **"Ask About This Step"**.

## Installation & Setup

### Backend Dependencies
```bash
cd backend
pip install -r requirements.txt
```

Required system binaries on `PATH`:
- **FFmpeg & ffprobe** (verified with FFmpeg 8.1)
- **LaTeX distribution** (MiKTeX / TeX Live) for Manim `MathTex`

### Optional Local Providers
1. **Local LLM (Ollama)**:
   ```bash
   ollama pull llama3
   set OLLAMA_ENABLED=true
   set OLLAMA_HOST=http://127.0.0.1:11434
   set OLLAMA_MODEL=llama3
   ```
2. **Local Neural TTS (Piper)**:
   - Install `piper` CLI binary (from https://github.com/rhasspy/piper) and download `.onnx` + `.onnx.json` voice models.
   - Configure environment variables:
     ```bash
     set PIPER_BIN=piper
     set PIPER_MODEL_EN=C:\models\piper\en_US-lessac-medium.onnx
     set PIPER_MODEL_HE=C:\models\piper\he_IL-model.onnx
     ```
   - Without Piper configured, `TTSEngine` automatically falls back to `edge-tts` (neural cloud EN & HE voices) and offline Windows SAPI.
3. **Remotion Motion Graphics Renderer**:
   ```bash
   cd frontend/remotion
   npm install
   ```
   When not installed, `HybridRendererRouter` seamlessly renders all scenes through Manim CE.

### Memory & GPU Tuning (RTX 3050 6 GB VRAM / CPU-First)
Defaults are CPU-safe (`THETAWISE_USE_GPU=false`, `THETAWISE_VIDEO_WORKERS=2`, `THETAWISE_SCENE_CONCURRENCY=1`, `THETAWISE_FFMPEG_PRESET=veryfast`).
To opt into NVENC GPU encoding when desired:
```bash
set THETAWISE_USE_GPU=true
set THETAWISE_MAX_VRAM_MB=4096
```

## API Endpoints

All endpoints require Bearer JWT or `session_token` cookie authentication and enforce strict user ownership:

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/video/generate` | Enqueue async video lesson job (202 Accepted) |
| `GET` | `/api/video/jobs` | List authenticated user's video jobs |
| `GET` | `/api/video/{job_id}` | Job status, progress, lesson objectives, scenes, and transcript |
| `GET` | `/api/video/{job_id}/progress` | Server-Sent Events (`text/event-stream`) live progress |
| `GET` | `/api/video/{job_id}/result` | Authenticated MP4 download (`?asset=vtt` or `?asset=srt` for subtitles) |
| `POST` | `/api/video/{job_id}/regenerate` | Regenerate lesson with new level/language/format/style |
| `DELETE` | `/api/video/{job_id}` | Cancel active render and delete DB records + stored assets |
| `POST` | `/api/video/{job_id}/ask-step` | Contextual AI Teacher Q&A ("Why did we do this?") |

## Running Tests

```bash
python -m unittest discover -s backend/engine/video/tests -p "test_*.py" -v
```
