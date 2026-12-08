# WMind (WolfMind)

WebApp PWA personal en la nube para generar sesiones de audio personalizadas (**Mañana**, **Manejando** y **Noche / Insomnio**) narradas con tu propia voz clonada y mezcladas con ondas binaurales y normalización `-16 LUFS`.

## Estructura del Proyecto
- `vault/source_docs/`: Tus 13 documentos originales exportados desde `Google Drive / Genio/` en formato Markdown.
- `vault/perfil_base.json`: Bóveda psicológica estructurada en 3 capas (Núcleo de Identidad, Anclas Sensoriales y Preguntas Rotativas).
- `backend/`: API FastAPI + Gemini LLM + Patrón Adaptador `VoiceProvider` (`fish_audio` / `elevenlabs` / `mock`) + motor binaural `numpy` + masterización `FFmpeg` + Web Push (VAPID).
- `frontend/`: PWA React + Vite + TypeScript en modo oscuro mínimo, con Timer/ETA en tiempo real, reproductor integrado y descarga directa MP3.
- `scripts/`: Utilidades para validar `perfil_base.json` y generar claves VAPID.

## Despliegue en la Nube desde GitHub

### 1. Base de Datos y Storage Privado (Supabase Free)
1. Crea un proyecto gratuito en Supabase y copia la cadena PostgreSQL en `DATABASE_URL`.
2. Crea un bucket **privado** llamado `wmind-audios` en Supabase Storage y configura `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` y `STORAGE_BACKEND=supabase`.

### 2. Backend en Google Cloud Run (`us-central1`)
1. Genera claves VAPID ejecutando:
   ```bash
   backend/.venv/bin/python scripts/generate_vapid_keys.py
   ```
2. Configura las variables de entorno en Cloud Run basadas en `.env.example` (`GEMINI_API_KEY`, `FISH_AUDIO_API_KEY`, `APP_SECRET_KEY`, `OWNER_ACCESS_PASSWORD`, `VAPID_*`, `DATABASE_URL`, `SUPABASE_*`).
3. Despliega el contenedor usando `backend/Dockerfile` (incluye Python 3.12 + `ffmpeg`).

### 3. Frontend PWA en Cloudflare Pages
1. Conecta el repositorio de GitHub a Cloudflare Pages.
2. Root directory: `frontend`, Build command: `npm run build`, Output directory: `dist`.
3. Define la variable de build `VITE_API_BASE_URL=https://tu-servicio-cloud-run.run.app`.
