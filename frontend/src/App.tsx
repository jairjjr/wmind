import { useCallback, useEffect, useState } from "react";
import {
  clearToken,
  fetchSessions,
  fetchVault,
  fetchVoices,
  getToken,
  startSessionGeneration
} from "./api/client";
import { CalibrationCard } from "./components/CalibrationCard";
import { GenerationTimer } from "./components/GenerationTimer";
import { LoginGate } from "./components/LoginGate";
import { ModeSelector } from "./components/ModeSelector";
import { SessionLibrary } from "./components/SessionLibrary";
import { VaultManager } from "./components/VaultManager";
import { WolfMark } from "./components/WolfMark";
import type {
  AtmosphereType,
  JobStatus,
  SessionItem,
  SessionMode,
  VaultSummary,
  VoiceProfile
} from "./types";

type Tab = "create" | "library" | "vault";

export function App() {
  const [authed, setAuthed] = useState<boolean>(() => Boolean(getToken()));
  const [tab, setTab] = useState<Tab>("create");
  const [mode, setMode] = useState<SessionMode>("morning");

  const [vault, setVault] = useState<VaultSummary | null>(null);
  const [voices, setVoices] = useState<VoiceProfile[]>([]);
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [loadingInit, setLoadingInit] = useState(false);
  const [sessionsLoading, setSessionsLoading] = useState(false);
  const [sessionsError, setSessionsError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [activeJob, setActiveJob] = useState<JobStatus | null>(null);
  const [highlightSessionId, setHighlightSessionId] = useState<string | null>(() => {
    const params = new URLSearchParams(window.location.search);
    return params.get("session");
  });

  const loadAll = useCallback(async () => {
    setLoadingInit(true);
    setError(null);
    try {
      const [vaultData, voiceData, sessionData] = await Promise.all([
        fetchVault(),
        fetchVoices(),
        fetchSessions()
      ]);
      setVault(vaultData);
      setVoices(voiceData);
      setSessions(sessionData);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Error cargando datos.";
      setError(message);
      if (!getToken()) {
        setAuthed(false);
      }
    } finally {
      setLoadingInit(false);
    }
  }, []);

  const reloadSessions = useCallback(async () => {
    setSessionsLoading(true);
    setSessionsError(null);
    try {
      const list = await fetchSessions();
      setSessions(list);
    } catch (err) {
      setSessionsError(err instanceof Error ? err.message : "No se pudieron cargar las sesiones.");
    } finally {
      setSessionsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (authed) {
      loadAll();
    }
  }, [authed, loadAll]);

  useEffect(() => {
    if (highlightSessionId) {
      setTab("library");
    }
  }, [highlightSessionId]);

  async function handleGenerate(payload: {
    mode: SessionMode;
    duration_target_min: number;
    atmosphere: AtmosphereType;
    focus_pillar: string | null;
    emotional_state: string;
    qa_pairs: Array<{ question: string; answer: string }>;
    voice_profile_id: string | null;
  }) {
    setSubmitting(true);
    setError(null);
    try {
      const job = await startSessionGeneration(payload);
      setActiveJob(job);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo iniciar la generación.");
    } finally {
      setSubmitting(false);
    }
  }

  const handleJobCompleted = useCallback(
    async (sessionId: string | null) => {
      await reloadSessions();
      setActiveJob(null);
      setHighlightSessionId(sessionId);
      setTab("library");
    },
    [reloadSessions]
  );

  if (!authed) {
    return <LoginGate onAuthenticated={() => setAuthed(true)} />;
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          <WolfMark size={30} />
          <div>
            <h1 className="brand">WMind</h1>
            <span className="muted" style={{ fontSize: "0.78rem", display: "block", lineHeight: 1 }}>
              WolfMind
            </span>
          </div>
        </div>
        <nav className="nav-tabs" aria-label="Navegación principal">
          <button
            type="button"
            className={`tab-btn ${tab === "create" ? "active" : ""}`}
            onClick={() => setTab("create")}
          >
            Crear
          </button>
          <button
            type="button"
            className={`tab-btn ${tab === "library" ? "active" : ""}`}
            onClick={() => setTab("library")}
          >
            Biblioteca ({sessions.length})
          </button>
          <button
            type="button"
            className={`tab-btn ${tab === "vault" ? "active" : ""}`}
            onClick={() => setTab("vault")}
          >
            Bóveda
          </button>
          <button
            type="button"
            className="tab-btn"
            onClick={() => {
              clearToken();
              setAuthed(false);
            }}
          >
            Salir
          </button>
        </nav>
      </header>

      {error && (
        <div className="error-box" role="alert">
          {error}
        </div>
      )}

      {loadingInit && !vault ? (
        <section className="panel">
          <p className="muted">Sincronizando tu Bóveda Psicológica...</p>
        </section>
      ) : null}

      {tab === "create" && vault && (
        <>
          {activeJob ? (
            <GenerationTimer
              initialJob={activeJob}
              onCompleted={handleJobCompleted}
              onReset={() => setActiveJob(null)}
            />
          ) : (
            <>
              <ModeSelector mode={mode} onChange={setMode} />
              <CalibrationCard
                mode={mode}
                vault={vault}
                voices={voices}
                submitting={submitting}
                onGenerate={handleGenerate}
              />
            </>
          )}
        </>
      )}

      {tab === "library" && (
        <SessionLibrary
          sessions={sessions}
          loading={sessionsLoading}
          error={sessionsError}
          highlightSessionId={highlightSessionId}
          onRefresh={reloadSessions}
          onGoCreate={() => setTab("create")}
        />
      )}

      {tab === "vault" && vault && (
        <VaultManager vault={vault} voices={voices} onReload={loadAll} />
      )}
    </main>
  );
}
export default App;
