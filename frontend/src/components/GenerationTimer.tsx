import { useEffect, useState } from "react";
import { buildJobEventsUrl, fetchJobStatus, subscribeDeviceToPush } from "../api/client";
import type { JobStatus } from "../types";

interface GenerationTimerProps {
  initialJob: JobStatus;
  onCompleted: (sessionId: string | null) => void;
  onReset: () => void;
}

export function GenerationTimer({ initialJob, onCompleted, onReset }: GenerationTimerProps) {
  const [job, setJob] = useState<JobStatus>(initialJob);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [pushStatus, setPushStatus] = useState<string | null>(null);
  const [pushError, setPushError] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setElapsedSec((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [initialJob.id]);

  useEffect(() => {
    let closed = false;
    const source = new EventSource(buildJobEventsUrl(initialJob.id));

    source.onmessage = (event) => {
      if (closed) return;
      try {
        const next = JSON.parse(event.data) as JobStatus;
        setJob(next);
        if (next.status === "completed") {
          source.close();
          onCompleted(next.session_id);
        } else if (next.status === "failed") {
          source.close();
        }
      } catch {
        // ignore malformed keepalive events
      }
    };

    source.onerror = () => {
      source.close();
      // Fallback polling when EventSource drops on mobile backgrounding
      const poll = window.setInterval(async () => {
        if (closed) {
          window.clearInterval(poll);
          return;
        }
        try {
          const next = await fetchJobStatus(initialJob.id);
          setJob(next);
          if (next.status === "completed") {
            window.clearInterval(poll);
            onCompleted(next.session_id);
          } else if (next.status === "failed") {
            window.clearInterval(poll);
          }
        } catch {
          // retry next tick
        }
      }, 2500);
    };

    return () => {
      closed = true;
      source.close();
    };
  }, [initialJob.id, onCompleted]);

  async function handleEnablePush() {
    setPushError(null);
    setPushStatus(null);
    try {
      await subscribeDeviceToPush();
      setPushStatus("Alertas Web Push activadas en este dispositivo.");
    } catch (err) {
      setPushError(err instanceof Error ? err.message : "No se pudieron activar las alertas.");
    }
  }

  const remaining = Math.max(0, job.estimated_seconds - elapsedSec);

  return (
    <section className="panel" aria-live="polite">
      <div className="row-between">
        <h2 className="section-title">Generando sesión en la nube</h2>
        <span className="muted">
          {elapsedSec}s transcurridos / ~{remaining}s restantes
        </span>
      </div>

      <p className="muted" style={{ marginTop: "6px" }}>
        {job.current_step}
      </p>

      <div className="progress-track" role="progressbar" aria-valuenow={job.progress_pct} aria-valuemin={0} aria-valuemax={100}>
        <div className="progress-fill" style={{ width: `${job.progress_pct}%` }} />
      </div>

      <p className="muted">
        El audio se procesa en segundo plano. Puedes cerrar o bloquear tu teléfono y recibirás una notificación push al terminar.
      </p>

      {pushStatus && <div className="ok-box">{pushStatus}</div>}
      {pushError && <div className="error-box">{pushError}</div>}

      <div className="row-between" style={{ marginTop: "14px" }}>
        <button type="button" className="secondary-btn" onClick={handleEnablePush}>
          Activar aviso Push en este teléfono
        </button>
        {job.status === "failed" && (
          <button type="button" className="secondary-btn" onClick={onReset}>
            Volver e intentar de nuevo
          </button>
        )}
      </div>

      {job.status === "failed" && job.error_message && (
        <div className="error-box" style={{ marginTop: "14px" }}>
          Falló la generación: {job.error_message}
        </div>
      )}
    </section>
  );
}
