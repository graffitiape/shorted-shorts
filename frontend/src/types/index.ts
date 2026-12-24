import type { EditorialStyle } from "../lib/editorialStyle"

export type Video = {
  editorial_style: EditorialStyle
  id: string
  youtube_url: string
  youtube_video_id: string
  title: string | null
  channel_name: string | null
  thumbnail_url: string | null
  duration_seconds: number | null
  status: string
  transcript_source: string | null
  clip_prompt: string
  clickbait_focus: boolean
  rights_confirmed: boolean
  rights_confirmed_at: string | null
  error_message: string | null
  summary: string | null
  topics: string[]
  created_at: string
  updated_at: string
}

export type TranscriptSegment = {
  id: string
  segment_index: number
  start_ms: number
  end_ms: number
  text: string
}

export type Candidate = {
  id: string
  video_id: string
  start_ms: number
  end_ms: number
  title: string
  summary: string
  suggested_caption: string
  reason: string
  editorial_score: number
  source: "ai" | "manual"
  created_at: string
  updated_at: string
}

export type Clip = {
  id: string
  post_id: string | null
  video_id: string
  candidate_id: string | null
  start_ms: number
  end_ms: number
  title: string
  caption: string
  status: string
  framing_mode: string
  logo_enabled: boolean
  subtitle_enabled: boolean
  file_path: string | null
  file_size_bytes: number | null
  duration_ms: number
  error_message: string | null
  created_at: string
  updated_at: string
}

export type SystemStatus = {
  max_video_duration_minutes: number
  local_only: boolean
  host: string
  ffmpeg_available: boolean
  codex_available: boolean
  claude_available: boolean
  database_writable: boolean
  media_writable: boolean
  videos: number
  generated_clips: number
  running_jobs: number
  disk_usage_bytes: number
}

export type AIStatus = {
  provider: "codex" | "claude" | "mock"
  status: "connected" | "not_available" | "authentication_required" | "error"
  message: string
  codex_version: string | null
  cli_version: string | null
}

export type StorageStatus = {
  database_path: string
  media_root: string
  generated_clips_bytes: number
  cache_bytes: number
  temporary_bytes: number
}

export type Brand = {
  id: string
  organization_name: string
  logo_path: string | null
  primary_color: string
  secondary_color: string
  subtitle_font_size: number
  subtitle_position: "bottom" | "middle" | "top"
  updated_at: string
}

