import type { Post, VideoTrim } from "../api/posts"

export function excerptLength(source: Post["source"]) {
  return (source.end_ms ?? 0) - (source.start_ms ?? 0)
}

export function videoRange(trim: VideoTrim | null, duration: number): VideoTrim {
  return trim ?? { start_ms: 0, end_ms: duration }
}

// The last slider tick always retains the exact file boundary, even between tenths.
export function moveHandle(trim: VideoTrim | null, duration: number, edge: "start" | "end", tick: number) {
  const { start_ms, end_ms } = videoRange(trim, duration)
  const ms = Math.max(0, tick * 100)
  const start = edge === "start" ? Math.min(ms, Math.floor(end_ms / 100) * 100 - 100) : start_ms
  const end = edge === "end" ? Math.min(duration, Math.max(start + 100, ms)) : end_ms
  return start === 0 && end === duration ? null : { start_ms: start, end_ms: end }
}

export function trimTime(ms: number) {
  const ticks = Math.round(ms / 100)
  return Math.floor(ticks / 600) + ":" + String(Math.floor(ticks / 10) % 60).padStart(2, "0") + "." + ticks % 10
}
