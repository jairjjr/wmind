export type SessionMode = "morning" | "driving" | "sleep";
export type AtmosphereType = "binaural_pure" | "brown_rain" | "warm_drone";

export interface VaultAnchor {
  id: string;
  slug: string;
  pillar: string;
  title: string;
  sensory_scene: string;
  affirmations: string[];
  safe_for_modes: string[];
  is_active: boolean;
  use_count: number;
}

export interface VaultSummary {
  owner_name: string;
  archetype_summary: string;
  daily_mantra: string;
  sacred_postulate: string;
  golden_rules: string[];
  anchors: VaultAnchor[];
  rotating_questions: Record<string, string[]>;
}

export interface EstimateResponse {
  estimated_seconds: number;
  provider: string;
  breakdown: Record<string, number>;
}

export interface JobStatus {
  id: string;
  mode: SessionMode;
  duration_target_min: number;
  atmosphere: AtmosphereType;
  provider_used: string;
  status: string;
  current_step: string;
  progress_pct: number;
  estimated_seconds: number;
  segments_done: number;
  segments_total: number;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  session_id: string | null;
}

export interface SessionItem {
  id: string;
  job_id: string;
  title: string;
  mode: SessionMode;
  atmosphere: AtmosphereType;
  script_text: string;
  duration_actual_sec: number;
  lufs_measured: number | null;
  generation_seconds: number;
  download_url: string;
  created_at: string;
}

export interface VoiceProfile {
  id: string;
  name: string;
  provider: string;
  provider_voice_id: string;
  recommended_mode: string;
  is_default: boolean;
  created_at: string;
}
