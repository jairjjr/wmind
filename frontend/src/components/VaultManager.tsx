import { useState, type FormEvent } from "react";
import {
  createVaultAnchor,
  linkVoiceProfile,
  subscribeDeviceToPush,
  toggleVaultAnchor,
  uploadVoiceSample
} from "../api/client";
import type { SessionMode, VaultSummary, VoiceProfile } from "../types";

interface VaultManagerProps {
  vault: VaultSummary;
  voices: VoiceProfile[];
  onReload: () => void;
}

export function VaultManager({ vault, voices, onReload }: VaultManagerProps) {
  const [voiceName, setVoiceName] = useState("");
  const [referenceId, setReferenceId] = useState("");
  const [voiceMode, setVoiceMode] = useState("all");
  const [sampleFile, setSampleFile] = useState<File | null>(null);
  const [anchorTitle, setAnchorTitle] = useState("");
  const [anchorPillar, setAnchorPillar] = useState("negocios_ingles");
  const [anchorScene, setAnchorScene] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleLinkVoice(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await linkVoiceProfile({
        name: voiceName,
        provider_voice_id: referenceId,
        recommended_mode: voiceMode,
        is_default: true
      });
      setVoiceName("");
      setReferenceId("");
      setStatusMsg("Perfil de voz vinculado correctamente.");
      onReload();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Error vinculando voz.");
    } finally {
      setBusy(false);
    }
  }

  async function handleUploadSample(e: FormEvent) {
    e.preventDefault();
    if (!sampleFile) return;
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const fd = new FormData();
      fd.append("name", voiceName || "Voz Jair Principal");
      fd.append("recommended_mode", voiceMode);
      fd.append("is_default", "true");
      fd.append("file", sampleFile);
      await uploadVoiceSample(fd);
      setSampleFile(null);
      setVoiceName("");
      setStatusMsg("Muestra subida y clonada en el proveedor de voz.");
      onReload();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "No se pudo clonar la muestra.");
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateAnchor(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const slug = anchorTitle
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "_")
        .replace(/^_|_$/g, "");
      await createVaultAnchor({
        slug: `${slug}_${Date.now() % 10000}`,
        pillar: anchorPillar,
        title: anchorTitle,
        sensory_scene: anchorScene,
        affirmations: [],
        safe_for_modes: ["morning", "driving"] as SessionMode[]
      });
      setAnchorTitle("");
      setAnchorScene("");
      setStatusMsg("Nueva escena agregada a tu Bóveda.");
      onReload();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "No se pudo guardar la escena.");
    } finally {
      setBusy(false);
    }
  }

  async function handleToggle(anchorId: string) {
    try {
      await toggleVaultAnchor(anchorId);
      onReload();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "No se pudo actualizar el ancla.");
    }
  }

  async function handlePushTest() {
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await subscribeDeviceToPush();
      setStatusMsg("Dispositivo suscrito a notificaciones Web Push.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "No se pudo suscribir el dispositivo.");
    }
  }

  return (
    <section>
      {statusMsg && <div className="ok-box">{statusMsg}</div>}
      {errorMsg && <div className="error-box">{errorMsg}</div>}

      <div className="panel">
        <div className="row-between">
          <div>
            <h2 className="section-title">Notificaciones en tu teléfono</h2>
            <p className="muted" style={{ margin: 0 }}>
              En iPhone debes instalar la app con Compartir y Añadir a pantalla de inicio antes de activar Web Push.
            </p>
          </div>
          <button type="button" className="secondary-btn" onClick={handlePushTest}>
            Activar Web Push
          </button>
        </div>
      </div>

      <div className="panel">
        <h2 className="section-title">Voces clonadas ({voices.length})</h2>
        {voices.length === 0 ? (
          <p className="muted">
            No has vinculado una voz todavía. Sube un WAV/MP3 limpio de 30s con tono pausado y grave, o pega un reference_id de Fish Audio.
          </p>
        ) : (
          <ul style={{ paddingLeft: "18px", marginBottom: "16px" }}>
            {voices.map((v) => (
              <li key={v.id} className="muted" style={{ color: "var(--text)", marginBottom: "4px" }}>
                <strong>{v.name}</strong> ({v.provider}) {v.is_default ? "[Predeterminada]" : ""}
              </li>
            ))}
          </ul>
        )}

        <form onSubmit={handleUploadSample} style={{ marginBottom: "18px" }}>
          <div className="field">
            <label htmlFor="voice-name">Nombre del perfil vocal</label>
            <input
              id="voice-name"
              className="input"
              value={voiceName}
              onChange={(e) => setVoiceName(e.target.value)}
              placeholder="Ej. Jair Hipnosis Grave"
              required
            />
          </div>
          <div className="field">
            <label htmlFor="voice-mode">Uso recomendado</label>
            <select
              id="voice-mode"
              className="select"
              value={voiceMode}
              onChange={(e) => setVoiceMode(e.target.value)}
            >
              <option value="all">Todos los modos</option>
              <option value="sleep">Noche / Hipnosis lenta</option>
              <option value="morning">Mañana / Enfoque firme</option>
              <option value="driving">Manejando</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="voice-file">Subir muestra WAV/MP3 para clonar</label>
            <input
              id="voice-file"
              type="file"
              accept="audio/wav,audio/mpeg,audio/mp3,audio/mp4"
              onChange={(e) => setSampleFile(e.target.files?.[0] || null)}
            />
          </div>
          <button type="submit" className="secondary-btn" disabled={busy || !sampleFile}>
            Subir muestra y crear clon
          </button>
        </form>

        <form onSubmit={handleLinkVoice}>
          <div className="field">
            <label htmlFor="ref-id">O vincular reference_id existente (Fish Audio)</label>
            <input
              id="ref-id"
              className="input"
              value={referenceId}
              onChange={(e) => setReferenceId(e.target.value)}
              placeholder="ID del modelo de voz en Fish Audio"
              required
            />
          </div>
          <button type="submit" className="secondary-btn" disabled={busy || !voiceName || !referenceId}>
            Vincular ID existente
          </button>
        </form>
      </div>

      <div className="panel">
        <h2 className="section-title">Escenas ancla en Bóveda ({vault.anchors.length})</h2>
        <p className="muted">
          Precargadas desde tus 13 documentos de Google Drive. Activa o pausa escenas según tu enfoque actual.
        </p>
        {vault.anchors.map((a) => (
          <div key={a.id} className="session-card">
            <div className="row-between">
              <div>
                <strong>{a.title}</strong>
                <div className="muted">
                  Pilar: {a.pillar} | Usos: {a.use_count}
                </div>
              </div>
              <button type="button" className="secondary-btn" onClick={() => handleToggle(a.id)}>
                {a.is_active ? "Activa" : "Pausada"}
              </button>
            </div>
            <p className="muted" style={{ marginTop: "8px", marginBottom: 0 }}>
              {a.sensory_scene}
            </p>
          </div>
        ))}

        <form onSubmit={handleCreateAnchor} style={{ marginTop: "16px" }}>
          <h3 className="section-title" style={{ fontSize: "1rem" }}>
            Agregar nueva meta o escena sensorial
          </h3>
          <div className="field">
            <label htmlFor="anchor-title">Título</label>
            <input
              id="anchor-title"
              className="input"
              value={anchorTitle}
              onChange={(e) => setAnchorTitle(e.target.value)}
              placeholder="Ej. Escuela de fútbol infantil"
              required
            />
          </div>
          <div className="field">
            <label htmlFor="anchor-pillar">Pilar</label>
            <select
              id="anchor-pillar"
              className="select"
              value={anchorPillar}
              onChange={(e) => setAnchorPillar(e.target.value)}
            >
              <option value="negocios_ingles">Negocios e Inglés</option>
              <option value="fisico">Físico</option>
              <option value="pareja">Pareja</option>
              <option value="familia_clan">Familia</option>
              <option value="musica_pasion">Música</option>
              <option value="patrimonio">Patrimonio</option>
              <option value="experiencias">Experiencias</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="anchor-scene">Escena sensorial en presente</label>
            <textarea
              id="anchor-scene"
              className="textarea"
              value={anchorScene}
              onChange={(e) => setAnchorScene(e.target.value)}
              placeholder="Describe lo que ves, escuchas y sientes en presente..."
              required
            />
          </div>
          <button type="submit" className="primary-btn" disabled={busy}>
            Guardar escena en Bóveda
          </button>
        </form>
      </div>
    </section>
  );
}
