"""Multi-mode hypnotic & active-coaching script generator with safety guardrails."""

from dataclasses import dataclass
import re
from typing import Literal

from google import genai
from google.genai import types

from app.models import DailyCheckin, VaultAnchor, VaultCore


SessionMode = Literal["morning", "driving", "sleep"]


@dataclass(frozen=True)
class ScriptSegment:
    kind: Literal["speech", "pause"]
    text: str = ""
    pause_seconds: float = 0.0


@dataclass(frozen=True)
class GeneratedScript:
    title: str
    raw_text: str
    segments: list[ScriptSegment]


TAG_PATTERN = re.compile(r"\[(PAUSA|RESPIRACION|RESPIRACIÓN)\s*:\s*(\d+(?:\.\d+)?)\s*s?\]", re.IGNORECASE)

DRIVING_FORBIDDEN_PHRASES = (
    "cierra los ojos",
    "cierra tus ojos",
    "cerrando los ojos",
    "párpados pesados",
    "parpados pesados",
    "siente tus párpados",
    "duérmete",
    "duermete",
    "sueño profundo",
    "sueno profundo",
    "desconéctate del entorno",
)

SLEEP_FORBIDDEN_PHRASES = (
    "abre los ojos",
    "abre tus ojos",
    "despierta con energía",
    "despierta con energia",
    "retorno energizado",
    "levántate ahora",
    "levantate ahora",
)


class ScriptSafetyError(ValueError):
    """Raised when a generated script violates physiological safety rules for its mode."""


def _mode_instructions(mode: SessionMode, duration_min: int) -> str:
    if mode == "morning":
        target_words = duration_min * 78
        return (
            f"MODO: MAÑANA AL DESPERTAR (~{duration_min} minutos, ~{target_words} palabras habladas).\n"
            "Estructura en 5 fases: "
            "1) Inducción y respiración consciente (sin somnolencia); "
            "2) Presencia corporal y postura firme; "
            "3) Visualización sensorial vívida en tiempo presente de sus metas; "
            "4) Anclaje de identidad y decretos en primera persona; "
            "5) Retorno energizado y lúcido para conquistar el día.\n"
            "Usa etiquetas de silencio frecuentes entre [PAUSA: 3s] y [PAUSA: 5s], "
            "y [RESPIRACION: 6s] en la fase inicial."
        )
    if mode == "driving":
        target_words = duration_min * 112
        return (
            f"MODO: CONDUCIENDO AL TRABAJO — DRIVING SAFE (~{duration_min} minutos, ~{target_words} palabras habladas).\n"
            "REGLA CRÍTICA DE SEGURIDAD: El usuario va manejando un vehículo con los ojos abiertos. "
            "ESTÁ ESTRICTAMENTE PROHIBIDO decir 'cierra los ojos', 'párpados pesados', 'relaja profundamente tu cuerpo', "
            "'sueño' o cualquier inducción de trance pasivo.\n"
            "Formato: Reprogramación consciente y coaching de alto rendimiento en primera y segunda persona.\n"
            "Estructura en 4 bloques: "
            "1) Anclaje de alerta y postura erguida al volante; "
            "2) Reencuadre estratégico de la jornada; "
            "3) Visualización activa de liderazgo, fluidez en inglés y ejecución; "
            "4) Decretos firmes de identidad.\n"
            "Usa solo pausas breves entre [PAUSA: 1s] y [PAUSA: 2s]."
        )
    target_words = duration_min * 52
    return (
        f"MODO: NOCHE / INSOMNIO (~{duration_min} minutos, ~{target_words} palabras habladas).\n"
        "REGLA CRÍTICA: Es un audio para conciliar sueño profundo. "
        "ESTÁ ESTRICTAMENTE PROHIBIDO incluir fase de retorno, despertar, 'abre los ojos' o activación final.\n"
        "Estructura en 4 fases descendentes: "
        "1) Corte amable del bucle mental y descarga de pendientes ('Ya no vives aquí'); "
        "2) Relajación somática descendente y respiración lenta; "
        "3) Refugio emocional seguro y gratitud simple; "
        "4) Desvanecimiento gradual con frases cada vez más cortas, suaves y espaciadas hasta el silencio.\n"
        "Usa pausas crecientes: empieza con [PAUSA: 4s], avanza a [PAUSA: 7s] y cierra con [PAUSA: 10s] a [PAUSA: 12s]."
    )


def build_prompt(
    mode: SessionMode,
    duration_min: int,
    core: VaultCore,
    anchors: list[VaultAnchor],
    checkin: DailyCheckin | None,
) -> str:
    """Assemble a concise, high-signal prompt from the 3-layer psychological vault."""
    anchors_block = "\n".join(
        f"- [{a.pillar.upper()}] {a.title}: {a.sensory_scene} "
        f"(Afirmaciones: {' | '.join(a.affirmations or [])})"
        for a in anchors
    )
    rules_block = "\n".join(f"- {rule}" for rule in (core.golden_rules or [])[:5])

    checkin_block = "Sin check-in adicional hoy; usa las anclas rotativas."
    if checkin:
        qa_text = "; ".join(f"{item['question']} -> {item['answer']}" for item in (checkin.qa_pairs or []))
        checkin_block = (
            f"Estado emocional reportado: {checkin.emotional_state or 'No especificado'}. "
            f"Enfoque elegido: {checkin.focus_pillar or 'Balance general'}. "
            f"Respuestas de calibración hoy: {qa_text or 'Ninguna'}."
        )

    return (
        f"Eres un especialista en hipnosis ericksoniana, programación neurolingüística y coaching ejecutivo en español.\n"
        f"Estás creando un guion privado y único para {core.owner_name}.\n\n"
        f"PERFIL NÚCLEO:\n{core.archetype_summary}\n"
        f"Postulado central: {core.sacred_postulate}\n"
        f"Mantra: {core.daily_mantra}\n"
        f"Reglas de soberanía:\n{rules_block}\n\n"
        f"ESCENAS SENSORIALES SELECCIONADAS PARA HOY:\n{anchors_block}\n\n"
        f"CALIBRACIÓN DEL DÍA:\n{checkin_block}\n\n"
        f"{_mode_instructions(mode, duration_min)}\n\n"
        "FORMATO DE SALIDA OBLIGATORIO:\n"
        "- Primera línea exacta: TITULO: <título breve y evocador de máximo 8 palabras>\n"
        "- Luego escribe únicamente el texto narrado en español natural (primera o segunda persona, tono cercano, sobrio y profundo) "
        "intercalando únicamente etiquetas [PAUSA: Xs] o [RESPIRACION: Xs].\n"
        "- NO incluyas asteriscos, viñetas, encabezados de fase, emojis ni acotaciones entre paréntesis."
    )


def validate_script_safety(mode: SessionMode, text: str) -> None:
    """Reject scripts containing unsafe physiological cues for driving or sleep modes."""
    lowered = text.lower()
    if mode == "driving":
        for phrase in DRIVING_FORBIDDEN_PHRASES:
            if phrase in lowered:
                raise ScriptSafetyError(
                    f"Guion inseguro para modo conducción: contiene '{phrase}'."
                )
    elif mode == "sleep":
        for phrase in SLEEP_FORBIDDEN_PHRASES:
            if phrase in lowered:
                raise ScriptSafetyError(
                    f"Guion inválido para modo sueño/insomnio: contiene '{phrase}'."
                )


def _clean_spoken_text(text: str) -> str:
    cleaned = re.sub(r"[*_#`]+", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def parse_script_segments(raw_text: str, mode: SessionMode) -> GeneratedScript:
    """Extract title and split spoken blocks from pause tags."""
    lines = [line.strip() for line in raw_text.strip().splitlines() if line.strip()]
    title = f"Sesión WMind ({mode})"
    body_lines = lines
    if lines and lines[0].upper().startswith("TITULO:"):
        title = lines[0].split(":", 1)[1].strip()[:150] or title
        body_lines = lines[1:]

    body = "\n".join(body_lines)
    validate_script_safety(mode, body)

    segments: list[ScriptSegment] = []
    last_idx = 0
    for match in TAG_PATTERN.finditer(body):
        spoken = _clean_spoken_text(body[last_idx : match.start()])
        if spoken:
            segments.append(ScriptSegment(kind="speech", text=spoken))
        seconds = min(max(float(match.group(2)), 0.5), 20.0)
        segments.append(ScriptSegment(kind="pause", pause_seconds=seconds))
        last_idx = match.end()

    tail = _clean_spoken_text(body[last_idx:])
    if tail:
        segments.append(ScriptSegment(kind="speech", text=tail))

    if not any(seg.kind == "speech" for seg in segments):
        raise ValueError("El guion generado no contiene bloques narrados válidos.")

    return GeneratedScript(title=title, raw_text=body, segments=segments)


def generate_script_with_gemini(
    api_key: str,
    model_name: str,
    mode: SessionMode,
    duration_min: int,
    core: VaultCore,
    anchors: list[VaultAnchor],
    checkin: DailyCheckin | None,
) -> GeneratedScript:
    """Call Gemini API to synthesize a personalized script and validate safety rules."""
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY no configurada en el entorno del servidor.")

    client = genai.Client(api_key=api_key)
    prompt = build_prompt(mode, duration_min, core, anchors, checkin)

    last_error: Exception | None = None
    for attempt in range(2):
        extra = ""
        if attempt == 1 and last_error is not None:
            extra = f"\n\nCORRECCIÓN OBLIGATORIA: En tu intento previo fallaste esta regla: {last_error}. Corrígelo estrictamente."
        response = client.models.generate_content(
            model=model_name,
            contents=prompt + extra,
            config=types.GenerateContentConfig(
                temperature=0.75,
                max_output_tokens=4096,
            ),
        )
        raw_text = (response.text or "").strip()
        try:
            return parse_script_segments(raw_text, mode)
        except ScriptSafetyError as exc:
            last_error = exc

    raise last_error if last_error else RuntimeError("No se pudo generar un guion válido.")
