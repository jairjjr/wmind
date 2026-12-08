import { useEffect, useState, type FormEvent } from "react";
import { estimateSession } from "../api/client";
import type {
  AtmosphereType,
  EstimateResponse,
  SessionMode,
  VaultSummary,
  VoiceProfile
} from "../types";

interface CalibrationCardProps {
  mode: SessionMode;
  vault: VaultSummary;
  voices: VoiceProfile[];
  submitting: boolean;
  onGenerate: (payload: {
    mode: SessionMode;
    duration_target_min: number;
    atmosphere: AtmosphereType;
    focus_pillar: string | null;
    emotional_state: string;
    qa_pairs: Array<{ question: string; answer: string }>;
    voice_profile_id: string | null;
  }) => void;
}

const PILLARS = [
  { value: "", label: "Rotación automática (equilibrio global)" },
  { value: "fisico", label: "Templo de Acero (cuerpo 80 kg / 90 cm)" },
  { value: "pareja", label: "Fuego Sagrado (matrimonio y pasión)" },
  { value: "familia_clan", label: "Casa Grande y Clan" },
  { value: "musica_pasion", label: "Estudio Musical y Banda de Rock" },
  { value: "negocios_ingles", label: "Natural Foods e Inglés Fluido" },
  { value: "patrimonio", label: "Patrimonio y Jeep Grand Cherokee" },
  { value: "experiencias", label: "Viajes y Santiago Bernabéu" },
  { value: "anti_bucle", label: "Corte de Bucle y Descanso" }
];

export function CalibrationCard({
  mode,
  vault,
  voices,
  submitting,
  onGenerate
}: CalibrationCardProps) {
  const [durationMin, setDurationMin] = useState(12);
  const [atmosphere, setAtmosphere] = useState<AtmosphereType>(
    mode === "sleep" ? "brown_rain" : "binaural_pure"
  );
  const [focusPillar, setFocusPillar] = useState("");
  const [emotionalState, setEmotionalState] = useState("");
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [voiceId, setVoiceId] = useState<string>("");
  const [estimate, setEstimate] = useState<EstimateResponse | null>(null);

  const questions = (vault.rotating_questions[mode] || []).slice(0, 2);

  useEffect(() => {
    setAtmosphere(mode === "sleep" ? "brown_rain" : "binaural_pure");
  }, [mode]);

  useEffect(() => {
    let cancelled = false;
    estimateSession(mode, durationMin)
      .then((res) => {
        if (!cancelled) setEstimate(res);
      })
      .catch(() => {
        if (!cancelled) setEstimate(null);
      });
    return () => {
      cancelled = true;
    };
  }, [mode, durationMin]);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const qa_pairs = questions
      .map((q, idx) => ({ question: q, answer: (answers[idx] || "").trim() }))
      .filter((item) => item.answer.length > 0);

    onGenerate({
      mode,
      duration_target_min: durationMin,
      atmosphere,
      focus_pillar: focusPillar || null,
      emotional_state: emotionalState.trim(),
      qa_pairs,
      voice_profile_id: voiceId || null
    });
  }

  return (
    <form className="panel" onSubmit={handleSubmit}>
      <h2 className="section-title">2. Calibración y mezcla</h2>
      <p className="muted">
        Responde solo lo necesario para ajustar el guion de hoy. Si dejas campos vacíos, la bóveda rotará tus escenas automáticamente.
      </p>

      <div className="field">
        <label htmlFor="focus-pillar">Pilar prioritario</label>
        <select
          id="focus-pillar"
          className="select"
          value={focusPillar}
          onChange={(e) => setFocusPillar(e.target.value)}
        >
          {PILLARS.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </select>
      </div>

      <div className="row-between">
        <div className="field" style={{ flex: "1 1 180px" }}>
          <label htmlFor="duration-select">Duración objetivo</label>
          <select
            id="duration-select"
            className="select"
            value={durationMin}
            onChange={(e) => setDurationMin(Number(e.target.value))}
          >
            <option value={8}>8 minutos</option>
            <option value={12}>12 minutos</option>
            <option value={15}>15 minutos</option>
            <option value={20}>20 minutos</option>
          </select>
        </div>

        <div className="field" style={{ flex: "1 1 200px" }}>
          <label htmlFor="atmosphere-select">Fondo sonoro</label>
          <select
            id="atmosphere-select"
            className="select"
            value={atmosphere}
            onChange={(e) => setAtmosphere(e.target.value as AtmosphereType)}
          >
            <option value="binaural_pure">Ondas binaurales puras</option>
            <option value="brown_rain">Lluvia marrón + binaural</option>
            <option value="warm_drone">Drone armónico + binaural</option>
          </select>
        </div>
      </div>

      {voices.length > 0 && (
        <div className="field">
          <label htmlFor="voice-select">Perfil de voz</label>
          <select
            id="voice-select"
            className="select"
            value={voiceId}
            onChange={(e) => setVoiceId(e.target.value)}
          >
            <option value="">Voz predeterminada del proveedor</option>
            {voices.map((v) => (
              <option key={v.id} value={v.id}>
                {v.name} ({v.provider})
              </option>
            ))}
          </select>
        </div>
      )}

      <div className="field">
        <label htmlFor="emotional-state">¿Cómo despiertas o llegas ahora mismo?</label>
        <input
          id="emotional-state"
          type="text"
          className="input"
          value={emotionalState}
          onChange={(e) => setEmotionalState(e.target.value)}
          placeholder="Ej. Con energía, algo tenso por una junta, mente acelerada..."
        />
      </div>

      {questions.map((question, idx) => (
        <div key={question} className="field">
          <label htmlFor={`q-${idx}`}>{question}</label>
          <textarea
            id={`q-${idx}`}
            className="textarea"
            value={answers[idx] || ""}
            onChange={(e) => setAnswers((prev) => ({ ...prev, [idx]: e.target.value }))}
            placeholder="Respuesta breve (opcional)"
          />
        </div>
      ))}

      {estimate && (
        <p className="muted" style={{ marginBottom: "14px" }}>
          Tiempo estimado de creación: <strong>{estimate.estimated_seconds} segundos</strong>{" "}
          (motor: {estimate.provider}). Puedes cerrar la app y esperar el aviso push.
        </p>
      )}

      <button type="submit" className="primary-btn" disabled={submitting}>
        {submitting ? "Iniciando trabajo en la nube..." : "CREAR AUDIO"}
      </button>
    </form>
  );
}
