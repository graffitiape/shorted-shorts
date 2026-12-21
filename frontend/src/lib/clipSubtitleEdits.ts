import type { TranscriptSegment } from "../types"

export type SubtitleEdits = Record<string, string>

export function selectedSubtitleEdits(selected: TranscriptSegment[], edits: SubtitleEdits) {
  return selected
    .filter((segment) => edits[segment.id] != null && edits[segment.id].trim() !== segment.text)
    .map((segment) => ({ segment_id: segment.id, text: edits[segment.id].trim() }))
}

export function subtitleEditError(selected: TranscriptSegment[], edits: SubtitleEdits) {
  if (selected.some((segment) => edits[segment.id] != null && !edits[segment.id].trim())) return "Subtitle text cannot be empty. Enter the corrected words or restore the original."
  if (selected.some((segment) => (edits[segment.id]?.length ?? 0) > 4000)) return "Each subtitle line must be 4,000 characters or fewer."
  return null
}
