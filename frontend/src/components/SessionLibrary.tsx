import { useEffect, useRef, useState } from "react";
import { resolveApiUrl } from "../api/client";
import type { SessionItem } from "../types";

interface SessionLibraryProps {
  sessions: SessionItem[];
  loading: boolean;
  error: string | null;
  highlightSessionId: string | null;
  onRefresh: () => void;
  onGoCreate: () => void;
}

function formatDuration(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

export function SessionLibrary({
  sessions,
  loading,
  error,
  highlightSessionId,
  onRefresh,
  onGoCreate
}: SessionLibraryProps) {
  const [activeScript, setActiveScript] = useState<SessionItem | null>(null);
  const audioRefs = useRef<Record<string, HTMLAudioElement | null>>({});

  useEffect(() => {
    if (!activeScript) return;
    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setActiveScript(null);
      }
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [activeScript]);

  function skipAudio(sessionId: string, deltaSeconds: number) {
    const el = audioRefs.current[sessionId];
    if (!el) return;
    el.currentTime = Math.max(0, el.currentTime + deltaSeconds);
  }

  if (loading) {
    return (
      <section className="panel">
        <p className="muted">Cargando biblioteca de sesiones...</p>
      </section>
    );
  }

  if (error) {
    return (
      <section className="panel">
        <div className="error-box">{error}</div>
        <button type="button" className="secondary-btn" onClick={onRefresh}>
          Reintentar carga
        </button>
      </section>
    );
  }

  if (sessions.length === 0) {
    return (
      <section className="panel">
        <h2 className="section-title">Sin sesiones generadas todavía</h2>
        <p className="muted">
          Crea tu primer audio personalizado para mañana, manejo o noche y aparecerá aquí listo para reproducir sin conexión.
        </p>
        <button type="button" className="primary-btn" onClick={onGoCreate}>
          Ir a crear mi primer audio
        </button>
      </section>
    );
  }

  return (
    <section>
      <div className="row-between" style={{ marginBottom: "14px" }}>
        <h2 className="section-title" style={{ margin: 0 }}>
          Biblioteca de sesiones
        </h2>
        <button type="button" className="secondary-btn" onClick={onRefresh}>
          Actualizar
        </button>
      </div>

      {sessions.map((item) => {
        const streamUrl = resolveApiUrl(item.download_url);
        const downloadUrl = resolveApiUrl(`${item.download_url}&download=true`);
        const isHighlighted = highlightSessionId === item.id;
        return (
          <article
            key={item.id}
            className="session-card"
            style={isHighlighted ? { borderColor: "var(--accent)" } : undefined}
          >
            <div className="row-between" style={{ marginBottom: "8px" }}>
              <div>
                <strong>{item.title}</strong>
                <div className="muted">
                  Modo: {item.mode} | Duración: {formatDuration(item.duration_actual_sec)} | Generado en {item.generation_seconds}s
                </div>
              </div>
            </div>

            <audio
              ref={(el) => {
                audioRefs.current[item.id] = el;
              }}
              controls
              preload="none"
              src={streamUrl}
              style={{ width: "100%", margin: "10px 0" }}
            />

            <div className="row-between">
              <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                <button type="button" className="secondary-btn" onClick={() => skipAudio(item.id, -15)}>
                  -15s
                </button>
                <button type="button" className="secondary-btn" onClick={() => skipAudio(item.id, 15)}>
                  +15s
                </button>
                <button type="button" className="secondary-btn" onClick={() => setActiveScript(item)}>
                  Ver guion
                </button>
              </div>
              <a className="secondary-btn" href={downloadUrl} download>
                Descargar MP3
              </a>
            </div>
          </article>
        );
      })}

      {activeScript && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="script-modal-title"
          onClick={() => setActiveScript(null)}
        >
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="row-between" style={{ marginBottom: "12px" }}>
              <h3 id="script-modal-title" className="section-title" style={{ margin: 0 }}>
                {activeScript.title}
              </h3>
              <button type="button" className="secondary-btn" onClick={() => setActiveScript(null)}>
                Cerrar
              </button>
            </div>
            <pre
              style={{
                whiteSpace: "pre-wrap",
                fontFamily: "inherit",
                lineHeight: 1.6,
                margin: 0
              }}
            >
              {activeScript.script_text}
            </pre>
          </div>
        </div>
      )}
    </section>
  );
}
