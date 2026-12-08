import type { SessionMode } from "../types";

interface ModeSelectorProps {
  mode: SessionMode;
  onChange: (mode: SessionMode) => void;
}

const MODES: Array<{ id: SessionMode; label: string; detail: string }> = [
  {
    id: "morning",
    label: "Mañana al despertar",
    detail: "Theta a Alfa (5 a 10 Hz). Activación lúcida."
  },
  {
    id: "driving",
    label: "Manejando",
    detail: "Alfa alto (14 Hz). Alerta activa, sin inducción."
  },
  {
    id: "sleep",
    label: "Noche / Insomnio",
    detail: "Theta a Delta (6 a 2 Hz). Corte de bucle y silencio."
  }
];

export function ModeSelector({ mode, onChange }: ModeSelectorProps) {
  return (
    <section className="panel" aria-labelledby="mode-heading">
      <h2 id="mode-heading" className="section-title">
        1. Momento del día
      </h2>
      <p className="muted">
        El ritmo de voz, las pausas y la frecuencia binaural se adaptan de forma segura al contexto elegido.
      </p>
      <div className="mode-grid" role="radiogroup" aria-label="Modo de sesión">
        {MODES.map((item) => {
          const selected = mode === item.id;
          return (
            <button
              key={item.id}
              type="button"
              role="radio"
              aria-checked={selected}
              className={`mode-card ${selected ? "selected" : ""}`}
              onClick={() => onChange(item.id)}
            >
              <span className="mode-name">{item.label}</span>
              <span className="mode-meta">{item.detail}</span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
