"""Unit tests for script parser and physiological safety guardrails."""

import pytest

from app.services.script_generator import (
    ScriptSafetyError,
    parse_script_segments,
    validate_script_safety,
)


def test_parse_script_segments_extracts_title_and_pauses():
    raw = (
        "TITULO: Mañana de Liderazgo\n"
        "Respira hondo y ocupa tu lugar. [RESPIRACION: 6s]\n"
        "Visualiza tu estudio musical con total claridad. [PAUSA: 4.5s]\n"
        "Hecho está."
    )
    parsed = parse_script_segments(raw, mode="morning")
    assert parsed.title == "Mañana de Liderazgo"
    assert len(parsed.segments) == 5
    assert parsed.segments[0].kind == "speech"
    assert parsed.segments[1].kind == "pause"
    assert parsed.segments[1].pause_seconds == 6.0
    assert parsed.segments[3].pause_seconds == 4.5


def test_driving_mode_rejects_sleepy_cues():
    unsafe = "Mientras manejas, cierra los ojos un momento y siente tus párpados pesados."
    with pytest.raises(ScriptSafetyError):
        validate_script_safety("driving", unsafe)


def test_sleep_mode_rejects_waking_cues():
    unsafe = "Ahora abre los ojos y despierta con energía para iniciar el día."
    with pytest.raises(ScriptSafetyError):
        validate_script_safety("sleep", unsafe)


def test_valid_driving_and_sleep_scripts_pass():
    validate_script_safety(
        "driving",
        "Endereza tu espalda al volante. Mantén la mirada atenta y la mente afilada.",
    )
    validate_script_safety(
        "sleep",
        "El bucle del pasado ya no vive aquí. Suelta cada pendiente hasta mañana.",
    )
