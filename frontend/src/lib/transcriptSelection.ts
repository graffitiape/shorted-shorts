import type { TranscriptSegment } from "../types"

export type ClipRange = { startMs: number | null; endMs: number | null }

// Match the renderer: rolling captions stop when the next cue begins.
export function prepareTranscript(segments: TranscriptSegment[]) {
  const result: TranscriptSegment[] = []
  for (const segment of [...segments].sort((a, b) => a.start_ms - b.start_ms || a.end_ms - b.end_ms)) {
    if (segment.end_ms <= segment.start_ms) continue
    while (result.length && result[result.length - 1].end_ms > segment.start_ms) {
      const previous = result[result.length - 1]
      previous.end_ms = segment.start_ms
      if (previous.end_ms > previous.start_ms) break
      result.pop()
    }
    result.push({ ...segment })
  }
  return result
}

export function segmentsInRange(segments: TranscriptSegment[], range: ClipRange) {
  const { startMs, endMs } = range
  if (startMs == null || endMs == null || startMs >= endMs) return []
  return segments.filter((segment) => segment.end_ms > startMs && segment.start_ms < endMs)
}

export function toggleTranscriptSegment(segments: TranscriptSegment[], range: ClipRange, id: string): ClipRange {
  const segment = segments.find((item) => item.id === id)
  if (!segment) return range
  const selected = segmentsInRange(segments, range)
  const index = selected.findIndex((item) => item.id === id)
  if (index === -1) {
    if (!selected.length) return { startMs: segment.start_ms, endMs: segment.end_ms }
    return { startMs: Math.min(range.startMs!, segment.start_ms), endMs: Math.max(range.endMs!, segment.end_ms) }
  }
  if (selected.length === 1) return { startMs: null, endMs: null }
  if (index === 0) return { ...range, startMs: selected[1].start_ms }
  if (index === selected.length - 1) return { ...range, endMs: selected[index - 1].end_ms }
  return range
}

export function secondsToMilliseconds(value: string) {
  return value.trim() && Number.isFinite(Number(value)) ? Math.round(Number(value) * 1000) : null
}

export function clipRangeError({ startMs, endMs }: ClipRange) {
  if (startMs == null || endMs == null) return "Choose the first and last subtitle lines, or enter both times."
  if (startMs < 0 || startMs >= endMs) return "Clip start must be before the end and cannot be negative."
  if (endMs - startMs < 15_000 || endMs - startMs > 90_000) return "Clips must be 15–90 seconds. Adjust the selected lines or times."
  return null
}
