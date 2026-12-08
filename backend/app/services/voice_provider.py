"""VoiceProvider Adapter Pattern supporting Fish Audio (primary), ElevenLabs, and Mock."""

from abc import ABC, abstractmethod
import asyncio
import io
import math
import struct
import wave

import httpx

from app.config import Settings


class VoiceProviderError(RuntimeError):
    """Raised when a remote TTS provider fails or is misconfigured."""


class BaseVoiceProvider(ABC):
    """Unified interface for voice cloning and speech segment synthesis."""

    name: str

    @abstractmethod
    async def synthesize_segment(self, text: str, voice_id: str, mode: str) -> bytes:
        """Synthesize a single spoken text block and return WAV or MP3 bytes."""

    @abstractmethod
    async def create_voice_clone(
        self,
        title: str,
        sample_bytes: bytes,
        filename: str,
        content_type: str,
    ) -> str:
        """Upload a clean voice sample and return the provider's remote voice/reference ID."""

    @abstractmethod
    def estimate_seconds_per_segment(self) -> float:
        """Average inference latency per speech segment for ETA estimation."""


class FishAudioProvider(BaseVoiceProvider):
    """Fish Audio TTS & private voice cloning adapter."""

    name = "fish_audio"
    TTS_URL = "https://api.fish.audio/v1/tts"
    MODEL_URL = "https://api.fish.audio/model"

    def __init__(self, api_key: str, model: str = "s2.1-pro") -> None:
        if not api_key:
            raise VoiceProviderError("FISH_AUDIO_API_KEY no configurada.")
        self.api_key = api_key
        self.model = model

    async def synthesize_segment(self, text: str, voice_id: str, mode: str) -> bytes:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "model": self.model,
        }
        payload: dict = {
            "text": text,
            "format": "wav",
            "latency": "balanced",
        }
        if voice_id:
            payload["reference_id"] = voice_id

        last_exc: Exception | None = None
        async with httpx.AsyncClient(timeout=60.0) as client:
            for attempt in range(3):
                try:
                    resp = await client.post(self.TTS_URL, headers=headers, json=payload)
                    if resp.status_code == 200:
                        return resp.content
                    if resp.status_code in (429, 500, 502, 503, 504):
                        last_exc = VoiceProviderError(
                            f"Fish Audio HTTP {resp.status_code}: {resp.text[:200]}"
                        )
                        await asyncio.sleep(1.2 * (attempt + 1))
                        continue
                    raise VoiceProviderError(
                        f"Fish Audio error HTTP {resp.status_code}: {resp.text[:300]}"
                    )
                except httpx.RequestError as exc:
                    last_exc = exc
                    await asyncio.sleep(1.2 * (attempt + 1))

        raise VoiceProviderError(f"Fish Audio falló tras reintentos: {last_exc}")

    async def create_voice_clone(
        self,
        title: str,
        sample_bytes: bytes,
        filename: str,
        content_type: str,
    ) -> str:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        data = {
            "type": "tts",
            "title": title,
            "description": "Clon privado WMind",
            "visibility": "private",
            "train_mode": "fast",
        }
        files = [("voices", (filename, sample_bytes, content_type))]
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(self.MODEL_URL, headers=headers, data=data, files=files)
            if resp.status_code not in (200, 201):
                raise VoiceProviderError(
                    f"No se pudo crear el clon en Fish Audio ({resp.status_code}): {resp.text[:300]}"
                )
            body = resp.json()
            model_id = body.get("_id") or body.get("id")
            if not model_id:
                raise VoiceProviderError("Fish Audio no devolvió un ID de modelo válido.")
            return str(model_id)

    def estimate_seconds_per_segment(self) -> float:
        return 3.0


class ElevenLabsProvider(BaseVoiceProvider):
    """Optional ElevenLabs adapter interchangeable via VOICE_PROVIDER=elevenlabs."""

    name = "elevenlabs"
    BASE_URL = "https://api.elevenlabs.io/v1"

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise VoiceProviderError("ELEVENLABS_API_KEY no configurada.")
        self.api_key = api_key

    async def synthesize_segment(self, text: str, voice_id: str, mode: str) -> bytes:
        if not voice_id:
            raise VoiceProviderError("Se requiere voice_id para ElevenLabs.")
        url = f"{self.BASE_URL}/text-to-speech/{voice_id}"
        headers = {
            "xi-api-key": self.api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        }
        payload = {
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {
                "stability": 0.65 if mode != "driving" else 0.55,
                "similarity_boost": 0.85,
            },
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                raise VoiceProviderError(
                    f"ElevenLabs error HTTP {resp.status_code}: {resp.text[:300]}"
                )
            return resp.content

    async def create_voice_clone(
        self,
        title: str,
        sample_bytes: bytes,
        filename: str,
        content_type: str,
    ) -> str:
        url = f"{self.BASE_URL}/voices/add"
        headers = {"xi-api-key": self.api_key}
        data = {"name": title, "description": "Clon privado WMind"}
        files = [("files", (filename, sample_bytes, content_type))]
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(url, headers=headers, data=data, files=files)
            if resp.status_code not in (200, 201):
                raise VoiceProviderError(
                    f"No se pudo crear el clon en ElevenLabs ({resp.status_code}): {resp.text[:300]}"
                )
            voice_id = resp.json().get("voice_id")
            if not voice_id:
                raise VoiceProviderError("ElevenLabs no devolvió voice_id.")
            return str(voice_id)

    def estimate_seconds_per_segment(self) -> float:
        return 3.2


class MockVoiceProvider(BaseVoiceProvider):
    """Deterministic local WAV synthesizer for offline tests without API billing."""

    name = "mock"

    async def synthesize_segment(self, text: str, voice_id: str, mode: str) -> bytes:
        sample_rate = 24000
        duration_sec = max(0.35, min(2.0, len(text.split()) * 0.06))
        num_samples = int(sample_rate * duration_sec)
        freq = 165.0 if mode == "sleep" else 190.0

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            frames = bytearray()
            for i in range(num_samples):
                val = int(4500 * math.sin(2.0 * math.pi * freq * (i / sample_rate)))
                frames.extend(struct.pack("<h", val))
            wf.writeframes(bytes(frames))
        return buf.getvalue()

    async def create_voice_clone(
        self,
        title: str,
        sample_bytes: bytes,
        filename: str,
        content_type: str,
    ) -> str:
        return f"mock_voice_{abs(hash(title)) % 100000}"

    def estimate_seconds_per_segment(self) -> float:
        return 0.2


def build_voice_provider(settings: Settings) -> BaseVoiceProvider:
    """Instantiate the active VoiceProvider configured in environment variables."""
    if settings.voice_provider == "mock":
        return MockVoiceProvider()
    if settings.voice_provider == "elevenlabs":
        return ElevenLabsProvider(api_key=settings.elevenlabs_api_key)
    return FishAudioProvider(
        api_key=settings.fish_audio_api_key,
        model=settings.fish_audio_model,
    )
