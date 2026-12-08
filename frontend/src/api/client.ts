import type {
  AtmosphereType,
  EstimateResponse,
  JobStatus,
  SessionItem,
  SessionMode,
  VaultAnchor,
  VaultSummary,
  VoiceProfile
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") || "";
const TOKEN_KEY = "wmind_owner_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export function resolveApiUrl(path: string): string {
  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }
  return `${API_BASE}${path}`;
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(resolveApiUrl(path), { ...init, headers });
  if (response.status === 401) {
    clearToken();
    throw new Error("Sesión expirada. Ingresa tu clave nuevamente.");
  }
  if (!response.ok) {
    let detail = `Error HTTP ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload.detail) detail = payload.detail;
    } catch {
      // keep HTTP status fallback when response is not JSON
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export async function loginOwner(password: string): Promise<string> {
  const res = await apiFetch<{ access_token: string }>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ password })
  });
  setToken(res.access_token);
  return res.access_token;
}

export function fetchVault(): Promise<VaultSummary> {
  return apiFetch<VaultSummary>("/api/vault");
}

export function toggleVaultAnchor(anchorId: string): Promise<VaultAnchor> {
  return apiFetch<VaultAnchor>(`/api/vault/anchors/${anchorId}/toggle`, {
    method: "PATCH"
  });
}

export function createVaultAnchor(payload: {
  slug: string;
  pillar: string;
  title: string;
  sensory_scene: string;
  affirmations: string[];
  safe_for_modes: SessionMode[];
}): Promise<VaultAnchor> {
  return apiFetch<VaultAnchor>("/api/vault/anchors", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function estimateSession(mode: SessionMode, durationTargetMin: number): Promise<EstimateResponse> {
  return apiFetch<EstimateResponse>("/api/sessions/estimate", {
    method: "POST",
    body: JSON.stringify({ mode, duration_target_min: durationTargetMin })
  });
}

export function startSessionGeneration(payload: {
  mode: SessionMode;
  duration_target_min: number;
  atmosphere: AtmosphereType;
  focus_pillar: string | null;
  emotional_state: string;
  qa_pairs: Array<{ question: string; answer: string }>;
  voice_profile_id: string | null;
}): Promise<JobStatus> {
  return apiFetch<JobStatus>("/api/sessions/generate", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function fetchJobStatus(jobId: string): Promise<JobStatus> {
  return apiFetch<JobStatus>(`/api/sessions/jobs/${jobId}`);
}

export function buildJobEventsUrl(jobId: string): string {
  const token = encodeURIComponent(getToken() || "");
  return resolveApiUrl(`/api/sessions/jobs/${jobId}/events?token=${token}`);
}

export function fetchSessions(): Promise<SessionItem[]> {
  return apiFetch<SessionItem[]>("/api/sessions");
}

export function fetchVoices(): Promise<VoiceProfile[]> {
  return apiFetch<VoiceProfile[]>("/api/voices");
}

export function linkVoiceProfile(payload: {
  name: string;
  provider_voice_id: string;
  recommended_mode: string;
  is_default: boolean;
}): Promise<VoiceProfile> {
  return apiFetch<VoiceProfile>("/api/voices/link", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function uploadVoiceSample(formData: FormData): Promise<VoiceProfile> {
  return apiFetch<VoiceProfile>("/api/voices/upload", {
    method: "POST",
    body: formData
  });
}

export async function subscribeDeviceToPush(): Promise<{ status: string }> {
  if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
    throw new Error("Tu navegador no soporta notificaciones Web Push.");
  }
  const permission = await Notification.requestPermission();
  if (permission !== "granted") {
    throw new Error("Permiso de notificaciones denegado en el dispositivo.");
  }

  const { public_key } = await apiFetch<{ public_key: string }>("/api/push/vapid-public-key");
  if (!public_key) {
    throw new Error("El servidor aún no tiene configurada la clave VAPID_PUBLIC_KEY.");
  }

  const registration = await navigator.serviceWorker.ready;
  const sub = await registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: urlBase64ToUint8Array(public_key)
  });
  const json = sub.toJSON();
  return apiFetch<{ status: string }>("/api/push/subscribe", {
    method: "POST",
    body: JSON.stringify({
      endpoint: json.endpoint || "",
      p256dh: json.keys?.p256dh || "",
      auth: json.keys?.auth || "",
      device_label: navigator.userAgent.includes("iPhone") ? "iPhone PWA" : "Dispositivo PWA"
    })
  });
}

function urlBase64ToUint8Array(base64String: string): Uint8Array<ArrayBuffer> {
  const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
  const raw = atob(base64);
  const buffer = new ArrayBuffer(raw.length);
  const output = new Uint8Array(buffer);
  for (let i = 0; i < raw.length; ++i) {
    output[i] = raw.charCodeAt(i);
  }
  return output;
}
