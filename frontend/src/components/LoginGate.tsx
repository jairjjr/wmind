import { useState, type FormEvent } from "react";
import { loginOwner } from "../api/client";
import { WolfMark } from "./WolfMark";

interface LoginGateProps {
  onAuthenticated: () => void;
}

export function LoginGate({ onAuthenticated }: LoginGateProps) {
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await loginOwner(password);
      onAuthenticated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo validar tu clave.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="app-shell">
      <section className="panel" style={{ marginTop: "48px" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "12px", marginBottom: "8px" }}>
          <WolfMark size={36} />
          <div>
            <h1 className="section-title" style={{ margin: 0 }}>WMind</h1>
            <span className="muted" style={{ fontSize: "0.82rem" }}>WolfMind</span>
          </div>
        </div>
        <p className="muted">
          Acceso privado a tu bóveda psicológica, perfiles de voz y biblioteca personal de sesiones.
        </p>
        {error && <div className="error-box" role="alert">{error}</div>}
        <form onSubmit={handleSubmit}>
          <div className="field">
            <label htmlFor="owner-password">Clave de acceso</label>
            <input
              id="owner-password"
              type="password"
              className="input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Ingresa tu clave maestra"
              required
              autoFocus
            />
          </div>
          <button type="submit" className="primary-btn" disabled={loading}>
            {loading ? "Validando acceso..." : "Entrar a la bóveda"}
          </button>
        </form>
      </section>
    </main>
  );
}
